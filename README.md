# CodeMentorAI

CodeMentorAI is a programming feedback project. The Phase 0 prototype runs Python and C submissions through Piston, grades them against test cases, and provides progressive hints. A frozen Python model can suggest likely logical errors as optional advice.

Phase 0, Phase 1.6, Phase 2.1 and Phase 2.2 are accepted. Phase 2.3 adds teacher-owned classrooms, student enrolment, join codes and archiving. Phase 2.3, its audit and remediation are approved for supervised local development at commit `76e1256`. Phase 2.4 assignment management passed independent review and local operational closure. Phase 2.5 adds student submissions and a separate grading worker for supervised local development.

## Project guides

| Document | Contents |
| --- | --- |
| [Development checkpoint](docs/DEVELOPMENT_CHECKPOINT.md) | Current handover, scope and verification |
| [Submissions](docs/SUBMISSIONS.md) | Submission API and result visibility |
| [Diagnostics and hints](docs/DIAGNOSTICS.md) | Frozen model policy, progressive hints and safe fallback |
| [Grading worker](docs/GRADING_WORKER.md) | Queue, recovery, scoring and worker operations |
| [Student frontend](docs/FRONTEND.md) | Start commands, student workflow, and browser verification |
| [Assignments](docs/ASSIGNMENTS.md) | Assignment contracts, versioning and reference validation |
| [Contributor instructions](AGENTS.md) | Persistent rules and verification |
| [Project status](PROJECT_STATUS.md) | Milestones, held-out results and remaining work |
| [Requirements](docs/REQUIREMENTS.md) | Product behavior, privacy and acceptance criteria |
| [Architecture](docs/ARCHITECTURE.md) | Proposed application layout and design decisions |
| [Backend implementation plan](docs/BACKEND_PLAN.md) | Database, migrations, access control, grading and rollout |
| [Authentication](docs/AUTHENTICATION.md) | Account provisioning, endpoint contracts and browser security |
| [Classrooms](docs/CLASSROOMS.md) | Ownership, membership, code management and classroom endpoints |
| [Phase 2.3F remediation](docs/PHASE_2_3_REMEDIATION.md) | Finding dispositions and verification |
| [Repository and artifacts](docs/REPOSITORY.md) | Version control and frozen bundle policy |

## Workspace

| Path | Contents |
| --- | --- |
| [backend/](backend/) | FastAPI, database configuration, migrations and integration tests |
| [engine/](engine/) | Piston execution and validation harnesses |
| [ml/scripts/](ml/scripts/) | Phase 0 orchestration, inference, hints and experiments |
| [ml/models/frozen_v1/](ml/models/frozen_v1/) | Immutable model, schema, dependencies, references and checksums |
| [ml/knowledge_base/](ml/knowledge_base/) | Progressive hints |
| [ml/data/](ml/data/), [ml/validation/](ml/validation/), [ml/results/](ml/results/) | Datasets, held-out fixtures and recorded benchmark evidence |

## Run the local stack from VS Code WSL

Open the repository in VS Code's WSL workspace. Run these commands from the repository root:

```bash
./scripts/start.sh
./scripts/status.sh
./scripts/restart.sh
./scripts/stop.sh
```

Or choose **Tasks: Run Task** and select **CodeMentor AI: Start**, **Stop**, **Restart**, or **Check Status**. After startup, open [the workspace](http://127.0.0.1:5173/) or the [API docs](http://127.0.0.1:8000/docs).

The scripts use the existing Python 3.12 environment at `backend/tmp/phase5-venv`, the workspace Node toolchain in `frontend/tmp/toolchain`, and the installed Vite dependencies. They start the existing PostgreSQL and Piston containers with their current volumes and loopback bindings. Prepare these prerequisites and the private backend configuration using the setup sections below and the [frontend guide](docs/FRONTEND.md). If an app process was launched manually, stop it from its original terminal before using these commands.

Startup waits for PostgreSQL health, the Piston runtime API, backend readiness, the worker startup event, and the frontend and its API proxy. Check `tmp/local-stack/api.log`, `worker.log`, and `frontend.log` for the latest launches. Repeating Start reuses the running processes. Stop waits for the worker to finish its current bounded grading attempt before stopping the containers. Use `ML_ASSISTANCE_ENABLED=true ./scripts/restart.sh` for a supervised advisory ML session. A plain restart restores the default ML-disabled setting.

## Set up the local backend


Run from the repository root in Ubuntu WSL with Python 3.10.12, the Ubuntu venv package, Docker with Compose, and curl. Install into the separate backend environment.

```bash
cd backend
sh setup-venv.sh
```

The first-time setup generates the database password, JWT signing secret and restricted runtime password without printing them. It also adds missing Phase 2.2 settings to a private Phase 2.1 environment while preserving existing values. Run from `backend/`.

```bash
umask 077
python3 - <<'PYTHON'
from pathlib import Path
from secrets import token_hex, token_urlsafe

path = Path(".env")
template = Path(".env.example").read_text()
if not path.exists():
    template = template.replace("POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={token_hex(24)}\n")
    with path.open("x", encoding="utf-8") as env:
        env.write(template)
values = {
    "AUTH_JWT_SECRET": token_urlsafe(48),
    "AUTH_ORIGIN": "http://127.0.0.1:8000",
    "AUTH_COOKIE_SECURE": "false",
    "POSTGRES_RUNTIME_PASSWORD": token_hex(24),
}
lines = path.read_text(encoding="utf-8").splitlines()
for key, value in values.items():
    line = next((i for i, text in enumerate(lines) if text.startswith(key + "=")), None)
    if line is None:
        lines.append(f"{key}={value}")
    elif lines[line] == f"{key}=":
        lines[line] = f"{key}={value}"
path.chmod(0o600)
path.write_text("\n".join(lines) + "\n", encoding="utf-8")
PYTHON
```

Start PostgreSQL, apply the migrations, grant the runtime role its permissions, and run the PostgreSQL-backed tests.

```bash
docker compose up -d --wait postgres
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic check
.venv/bin/codementorai configure-local-runtime
.venv/bin/python -B -m pytest -q
```

Start FastAPI from the same directory.

```bash
.venv/bin/python -B -m uvicorn codementorai.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

| Local endpoint | Response |
| --- | --- |
| [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) | API reference and schema |
| [GET /api/v1/health](http://127.0.0.1:8000/api/v1/health) | HTTP 200, `{"status":"ok"}` |
| [GET /api/v1/ready](http://127.0.0.1:8000/api/v1/ready) | HTTP 200, `{"status":"ready"}`, or HTTP 503 with `database_unavailable` if PostgreSQL is unavailable |

PostgreSQL is published at `127.0.0.1:55432`. Change `POSTGRES_PORT` in `.env` if that port is in use. The named volume persists across stops. Run `docker compose stop postgres` from `backend/` to stop only that service. Keep both the API and database bound to loopback. The bootstrap role runs local migrations. The runtime role is restricted to the permissions provisioned by `configure-local-runtime`. The image initializes the database and its credentials on first use of the volume. Changing `.env` alone will not rotate an existing role password. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/), [Official PostgreSQL image](https://hub.docker.com/_/postgres).

## Provision the initial administrator

Run this once from `backend/` in an interactive terminal. Substitute your own email and name. The CLI prompts for an 8–128 character temporary password and its confirmation without echoing either value.

```bash
.venv/bin/codementorai init-admin --email admin@example.com --full-name "Initial Administrator"
```

Change that password after the first login. See the [authentication contract](docs/AUTHENTICATION.md) for the required request headers and account management flow.

## Use classrooms

Use the [classroom API](docs/CLASSROOMS.md) with a bearer token. An administrator provisions teacher and student accounts before enrolment. Teachers create and manage their own classrooms, and administrators may create classrooms on their behalf. Students can join with a code or be enrolled by a manager. Classroom APIs appear in the local Swagger UI.

For an existing database, stop the old API, apply the release schema with `alembic upgrade head` and rerun `codementorai configure-local-runtime`. Start the updated API after both steps. Revision 0004 preserves membership history and revokes older join codes, so generate fresh codes after upgrading from 0003.

## Use assignments

The [assignment API](docs/ASSIGNMENTS.md) supports teacher-owned draft editing, versioning, staff-only reference validation and publication. Students see published versions and public examples within their current classrooms. Phase 2.4 requires revision 0005 and refreshed runtime grants. Use the existing private Piston service for reference validation and the full backend suite.

## Run the grading worker

Follow the [worker guide](docs/GRADING_WORKER.md) to apply the current Alembic head, refresh runtime grants, and start the separate process using the locked backend interpreter. The API returns 202 for an accepted [submission](docs/SUBMISSIONS.md) and clients poll for results. Keep Piston and PostgreSQL private. Use the existing local Piston service for the full regression suite.

## Open the academic workspace

Follow the [frontend guide](docs/FRONTEND.md) to run the API, worker and Vite application on loopback. Vite serves the workspace on port 5173 and forwards API traffic to FastAPI on port 8000. For browser cookie endpoints, start the backend with `AUTH_ORIGIN=http://127.0.0.1:5173` and `AUTH_COOKIE_SECURE=false`. The default grading worker remains ML-disabled. Teachers manage classrooms, author and validate immutable assignment versions, and review grades. Administrators manage accounts and oversee academic records. See the [management verification report](docs/PHASE_3B_REVIEW.md).

## Use diagnostics and hints

Phase 2.6 uses revision 0007. Migrate and refresh runtime grants before starting the API and worker. Feedback is available independently of ML. Controlled Python diagnostics require the operator setting and classroom opt-in. See the [diagnostics API and policy](docs/DIAGNOSTICS.md).

## Academic analytics and reporting

Students can review progress and concept evidence, find eligible practice assignments, and export personal CSV reports. Teachers can analyse owned classrooms, and administrators can view institution-wide summaries. The [analytics guide](docs/ANALYTICS.md) defines the metrics, privacy scope and reports.

## Verify the backend from a clean install

Run `sh tests/check_clean_install.sh -q` from `backend/` with the local PostgreSQL service healthy and the private environment configured. This runs the same setup command in a temporary venv and uses disposable PostgreSQL databases. The installer prints the venv interpreter and pip paths and installs the exact lock pins. Refresh the lock from an isolated backend interpreter after reviewing selected version changes. Use that interpreter's `-m pip` and distribution inventory when regenerating the lock.

The running API requires dedicated PostgreSQL runtime credentials. Readiness checks the expected Alembic revision, current required permissions, database writability and authentication configuration. The liveness endpoint answers independently of PostgreSQL. The API defaults to a 128 KiB limit for HTTP request bodies, configurable with `MAX_REQUEST_BODY_BYTES`. Set matching or lower limits and bounded header/read timeouts at any deployment proxy.

## Verify Phase 0

Run from the root in Ubuntu WSL with Python 3.10.12. Reuse an existing `ml/venv/`. In a fresh checkout, with the Ubuntu `python3-venv` package available, create it and install the Phase 0 pins.

```bash
python3 -m venv ml/venv
ml/venv/bin/python -m pip install -r ml/requirements.txt
```

```bash
(cd ml/models/frozen_v1 && sha256sum --check --strict SHA256SUMS)
ml/venv/bin/python -m pip check
ml/venv/bin/python -B ml/scripts/test_inference.py
ml/venv/bin/python -B ml/scripts/test_hints.py
```

For the end-to-end smoke test, use the trusted loopback-only Piston instance at port 2000 with Python 3.12.0 and C 10.2.0.

```bash
curl --fail --silent --show-error http://localhost:2000/api/v2/runtimes
ml/venv/bin/python -B ml/scripts/test_core.py
```

Read the printed failure counts. Preserve the archived [held-out benchmark](ml/results/independent/benchmark_log.txt).

## Phase 5 local operations

Phase 5 uses a dedicated CPython 3.12.16 backend prefix and a Python 3.12 dependency lock. The original Python 3.10 environment remains available for rollback. From `backend/`, use an isolated uv installation and:

```sh
UV_PYTHON_INSTALL_DIR="$PWD/tmp/phase5-python" \
  UV_PYTHON_BIN_DIR="$PWD/tmp/phase5-tools-bin" uv python install 3.12.16
BACKEND_PYTHON="$PWD/tmp/phase5-python/cpython-3.12.16-linux-x86_64-gnu/bin/python3.12" \
  BACKEND_LOCK=requirements-py312.lock BACKEND_VENV="$PWD/tmp/phase5-venv" sh setup-venv.sh
tmp/phase5-venv/bin/python -B -m pytest -q -p no:cacheprovider
```

The runtime path shown above is the Ubuntu WSL x86-64 build. To roll back, stop only the local API and worker gracefully and use their previous `tmp/r2-venv/bin/python` commands with the same local configuration. Follow the [frontend guide](docs/FRONTEND.md) for current start commands.

Use the [security and retention guide](docs/SECURITY_AND_LIMITATIONS.md) for the separate maintenance identity, dry-run cleanup and runner limits. The [final feature matrix](docs/FINAL_FEATURE_MATRIX.md) records scope and release gaps. The [Phase 5 review](docs/PHASE_5_REVIEW.md) records observed verification.
