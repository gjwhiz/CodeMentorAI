# CodeMentorAI

CodeMentorAI is a programming feedback project. The Phase 0 prototype runs Python and C submissions through Piston, grades them against test cases, and provides progressive hints. A frozen Python model can suggest likely logical errors as optional advice.

Phase 0 verification and the Phase 1.6 foundation are accepted. Phase 2.1 provides a local FastAPI and PostgreSQL backend with health probes and Alembic migrations.

## Project guides

| Document | Contents |
| --- | --- |
| [Contributor instructions](AGENTS.md) | Persistent rules and verification |
| [Project status](PROJECT_STATUS.md) | Milestones, held-out results and remaining work |
| [Requirements](docs/REQUIREMENTS.md) | Product behavior, privacy and acceptance criteria |
| [Architecture](docs/ARCHITECTURE.md) | Proposed application layout and design decisions |
| [Backend implementation plan](docs/BACKEND_PLAN.md) | Database, migrations, access control, grading and rollout |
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

## Start the Phase 2.1 backend

Run from the repository root in Ubuntu WSL with Python 3.10.12, the Ubuntu venv package, Docker with Compose, and curl. Install into the separate backend environment.

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-build-isolation --no-deps -e '.[test]'
.venv/bin/python -m pip check
```

For first-time setup, run the following from `backend/` to create a private `.env`. The command generates a password and refuses to overwrite an existing file. Reuse that file on subsequent runs.

```bash
umask 077
python3 - <<'PYTHON'
from pathlib import Path
from secrets import token_hex

template = Path(".env.example").read_text()
with Path(".env").open("x", encoding="utf-8") as env:
    env.write(template.replace("POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={token_hex(24)}\n"))
PYTHON
```

Start PostgreSQL, apply the migration, and run the PostgreSQL-backed tests.

```bash
docker compose up -d --wait postgres
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic check
.venv/bin/python -B -m pytest -q
```

Start FastAPI from the same directory.

```bash
.venv/bin/python -B -m uvicorn codementorai.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

| Local endpoint | Response |
| --- | --- |
| [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) | API reference and schema |
| [GET /api/v1/health](http://127.0.0.1:8000/api/v1/health) | HTTP 200, `{"status":"ok"}` |
| [GET /api/v1/ready](http://127.0.0.1:8000/api/v1/ready) | HTTP 200, `{"status":"ready"}`, or HTTP 503 with `database_unavailable` if PostgreSQL is unavailable |

PostgreSQL is published at `127.0.0.1:55432`. Change `POSTGRES_PORT` in `.env` if that port is in use. The named volume persists across stops. Run `docker compose stop postgres` from `backend/` to stop only that service. Keep both the API and database bound to loopback. The bootstrap role is for local development. Use separate least-privilege API and migration roles before deployment. The image initializes the database and its credentials on first use of the volume. Changing `.env` alone will not rotate an existing role password. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/), [Official PostgreSQL image](https://hub.docker.com/_/postgres).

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
