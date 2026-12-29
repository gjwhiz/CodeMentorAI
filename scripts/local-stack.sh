#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
STATE="$ROOT/tmp/local-stack"
PYTHON="$ROOT/backend/tmp/phase5-venv/bin/python"
NODE="$ROOT/frontend/tmp/toolchain/node/bin/node"
VITE="$ROOT/frontend/node_modules/vite/bin/vite.js"
ML_ENABLED=${ML_ASSISTANCE_ENABLED:-false}
POSTGRES=codementorai-backend-postgres-1
PISTON=piston_api
API_URL=http://127.0.0.1:8000
FRONTEND_URL=http://127.0.0.1:5173
PISTON_URL=http://127.0.0.1:2000

die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

for tool in docker curl ss flock; do
  command -v "$tool" >/dev/null || die "$tool is required in WSL."
done
docker info --format '{{.ServerVersion}}' >/dev/null 2>&1 || die 'Docker is unavailable in this WSL terminal.'
mkdir -p -- "$STATE"
exec 9>"$STATE/stack.lock"
flock -w 10 9 || die "Another stack command is running. Check $STATE for logs."

request() { curl --noproxy '*' --fail --silent --max-time 2 "$1" >/dev/null 2>&1; }
container_state() { docker inspect --type container --format "$1" "$2" 2>/dev/null; }
running() { [[ $(container_state '{{.State.Running}}' "$1") == true ]]; }

private_binding() {
  local container=$1 expected=$2 bindings
  bindings=$(container_state '{{range $port, $bindings := .HostConfig.PortBindings}}{{range $bindings}}{{printf "%s %s:%s\n" $port .HostIp .HostPort}}{{end}}{{end}}' "$container") ||
    die "Container $container is missing. Follow the existing setup guide first."
  [[ $bindings == "$expected" ]] || die "$container does not have the expected loopback-only port binding."
}

process_tick() {
  local stat
  local -a fields
  IFS= read -r stat 2>/dev/null <"/proc/$1/stat" || return 1
  read -r -a fields <<< "${stat##*) }"
  [[ ${fields[0]:-Z} != Z && -n ${fields[19]:-} ]] || return 1
  printf '%s\n' "${fields[19]}"
}

matches_service() {
  local service=$1 pid=$2 cwd command
  local -a args
  cwd=$(readlink -f "/proc/$pid/cwd" 2>/dev/null) || return 1
  mapfile -d '' -t args 2>/dev/null <"/proc/$pid/cmdline" || return 1
  command=" ${args[*]} "
  case "$service:$cwd" in
    "api:$ROOT/backend") [[ $command == *" codementorai.main:create_app "* ]] ;;
    "worker:$ROOT/backend") [[ $command == *" -m codementorai.submissions.worker "* || $command == *"from codementorai.submissions.worker import main;"* ]] ;;
    "frontend:$ROOT/frontend") [[ $command == *"node_modules/vite/bin/vite.js "* || $command == *"node_modules/.bin/vite "* ]] ;;
    *) return 1 ;;
  esac
}

recorded_pid() {
  local service=$1 pid tick
  [[ -f $STATE/$service.pid ]] || return 1
  read -r pid tick <"$STATE/$service.pid" || return 1
  [[ $pid =~ ^[1-9][0-9]*$ && $tick =~ ^[0-9]+$ && $(process_tick "$pid") == "$tick" ]] || return 1
  printf '%s\n' "$pid"
}

managed_pid() {
  local service=$1 pid
  pid=$(recorded_pid "$service") && matches_service "$service" "$pid" || return 1
  printf '%s\n' "$pid"
}

unmanaged_pid() {
  local service=$1 managed pid
  managed=$(managed_pid "$service" || true)
  while read -r pid; do
    [[ -n $pid && $pid != "$managed" ]] || continue
    if matches_service "$service" "$pid"; then
      printf '%s\n' "$pid"
      return 0
    fi
  done < <(ps -u "$UID" -o pid=)
  return 1
}

reject_unmanaged() {
  local service pid
  for service in api worker frontend; do
    if pid=$(unmanaged_pid "$service"); then
      die "An unmanaged $service is running (PID $pid). Stop it from its original terminal and retry."
    fi
  done
}

await_ready() {
  local service=$1 timeout=$2
  shift 2
  local deadline=$((SECONDS + timeout))
  while true; do
    if [[ $service == api || $service == worker || $service == frontend ]]; then
      recorded_pid "$service" >/dev/null || die "$service exited or did not launch. See $STATE/$service.log."
      if managed_pid "$service" >/dev/null && "$@"; then break; fi
    elif "$@"; then
      break
    fi
    (( SECONDS < deadline )) || die "$service readiness timed out. Check ./scripts/status.sh and local logs in $STATE."
    sleep 1
  done
  printf '%s ready.\n' "$service"
}

postgres_ready() { running "$POSTGRES" && [[ $(container_state '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$POSTGRES") == healthy ]]; }
piston_ready() { running "$PISTON" && request "$PISTON_URL/api/v2/runtimes"; }
worker_ready() { grep -Fq '"grading_worker_started"' "$STATE/worker.log" 2>/dev/null; }
frontend_ready() { request "$FRONTEND_URL/" && request "$FRONTEND_URL/api/v1/ready"; }

start_container() {
  if ! running "$1"; then
    printf 'Starting %s.\n' "$1"
    docker start "$1" >/dev/null
  fi
}

launch() {
  local service=$1 cwd=$2 pid tick
  shift 2
  if pid=$(managed_pid "$service"); then
    printf '%s already running (PID %s).\n' "$service" "$pid"
    return
  fi
  pid=$("$PYTHON" -B - "$cwd" "$STATE/$service.log" "$@" <<'PYTHON'
import subprocess
import sys

directory, log_path, *command = sys.argv[1:]
with open(log_path, "wb") as log:
    child = subprocess.Popen(
        command, cwd=directory, stdin=subprocess.DEVNULL,
        stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    )
print(child.pid)
PYTHON
  ) || die "Could not launch $service. See $STATE/$service.log."
  tick=$(process_tick "$pid") || die "$service exited while starting. See $STATE/$service.log."
  printf '%s %s\n' "$pid" "$tick" >"$STATE/$service.pid"
  printf 'Started %s (PID %s).\n' "$service" "$pid"
}

validate_start() {
  [[ $ML_ENABLED == false || $ML_ENABLED == true ]] || die 'ML_ASSISTANCE_ENABLED must be true or false.'
  [[ -x $PYTHON ]] && "$PYTHON" -c 'import sys; assert sys.version_info[:2] == (3, 12)' ||
    die 'The verified Python 3.12 environment is missing. See README.md.'
  [[ -x $NODE && -f $VITE ]] || die 'The workspace Node toolchain or Vite dependencies are missing. See docs/FRONTEND.md.'
  [[ -f $ROOT/backend/.env ]] || die 'The private backend/.env is missing. See README.md.'
  private_binding "$POSTGRES" '5432/tcp 127.0.0.1:55432'
  private_binding "$PISTON" '2000/tcp 127.0.0.1:2000'
}

start() {
  reject_unmanaged
  if ! managed_pid api >/dev/null && [[ -n $(ss -H -ltn 'sport = :8000') ]]; then
    die 'Port 8000 is already occupied by another process.'
  fi
  if ! managed_pid frontend >/dev/null && [[ -n $(ss -H -ltn 'sport = :5173') ]]; then
    die 'Port 5173 is already occupied by another process.'
  fi

  start_container "$POSTGRES"
  await_ready PostgreSQL 60 postgres_ready
  start_container "$PISTON"
  await_ready Piston 60 piston_ready
  launch api "$ROOT/backend" env AUTH_ORIGIN="$FRONTEND_URL" AUTH_COOKIE_SECURE=false ML_ASSISTANCE_ENABLED="$ML_ENABLED" \
    "$PYTHON" -B -m uvicorn codementorai.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
  await_ready api 45 request "$API_URL/api/v1/ready"
  # Import the entry point so the worker uses its configured package logger.
  launch worker "$ROOT/backend" env LOG_LEVEL=INFO ML_ASSISTANCE_ENABLED="$ML_ENABLED" "$PYTHON" -u -B \
    -c 'from codementorai.submissions.worker import main; raise SystemExit(main())'
  await_ready worker 20 worker_ready
  launch frontend "$ROOT/frontend" env CI=true FRONTEND_PORT=5173 BACKEND_PORT=8000 "$NODE" "$VITE" --clearScreen false
  await_ready frontend 30 frontend_ready
  printf 'Workspace: %s/\nAPI docs: %s/docs\nLogs: %s\n' "$FRONTEND_URL" "$API_URL" "$STATE"
}

stop_process() {
  local service=$1 timeout=$2 pid tick deadline
  if pid=$(managed_pid "$service"); then
    tick=$(process_tick "$pid") || return 0
    printf 'Stopping %s (PID %s).\n' "$service" "$pid"
    if [[ $(process_tick "$pid") == "$tick" ]]; then kill -TERM "$pid" 2>/dev/null || true; fi
    deadline=$((SECONDS + timeout))
    while [[ $(process_tick "$pid") == "$tick" ]]; do
      (( SECONDS < deadline )) || die "$service is still shutting down. Retry stop after it finishes."
      sleep 1
    done
  fi
  rm -f -- "$STATE/$service.pid"
}

stop() {
  reject_unmanaged
  stop_process frontend 15
  stop_process api 60
  stop_process worker 280
  if running "$PISTON"; then docker stop "$PISTON" >/dev/null; fi
  if running "$POSTGRES"; then docker stop "$POSTGRES" >/dev/null; fi
  printf 'Local stack stopped. Logs: %s\n' "$STATE"
}

status_line() {
  local label=$1
  shift
  if "$@"; then printf '%-12s ready\n' "$label"
  else printf '%-12s stopped or not ready\n' "$label"
  fi
}

app_status() {
  local service=$1 pid
  shift
  if pid=$(managed_pid "$service"); then
    status_line "$service ($pid)" "$@"
  elif pid=$(unmanaged_pid "$service"); then
    printf '%-12s unmanaged (PID %s)\n' "$service" "$pid"
  else
    printf '%-12s stopped\n' "$service"
  fi
}

status() {
  status_line PostgreSQL postgres_ready
  status_line Piston piston_ready
  app_status api request "$API_URL/api/v1/ready"
  app_status worker worker_ready
  app_status frontend frontend_ready
  printf 'Logs: %s\n' "$STATE"
}

case "${1:-}" in
  start) validate_start; start ;;
  stop) stop ;;
  status) status ;;
  restart) validate_start; stop; start ;;
  *) die 'Expected start, stop, status or restart.' ;;
esac
