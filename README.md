# CodeMentorAI

CodeMentorAI is a programming feedback project. The Phase 0 prototype runs Python and C submissions through Piston, grades them against test cases, and provides progressive hints. A frozen Python model can suggest likely logical errors as optional advice.

Phase 0 verification is accepted. Phase 1.6 establishes the project documentation and local repository. The application architecture is described in the design documents.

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
| [engine/](engine/) | Piston execution and validation harnesses |
| [ml/scripts/](ml/scripts/) | Phase 0 orchestration, inference, hints and experiments |
| [ml/models/frozen_v1/](ml/models/frozen_v1/) | Immutable model, schema, dependencies, references and checksums |
| [ml/knowledge_base/](ml/knowledge_base/) | Progressive hints |
| [ml/data/](ml/data/), [ml/validation/](ml/validation/), [ml/results/](ml/results/) | Datasets, held-out fixtures and recorded benchmark evidence |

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
