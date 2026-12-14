# CodeMentorAI contributor instructions

## Scope and workflow

- Every development session must read and maintain [DEVELOPMENT_CHECKPOINT.md](docs/DEVELOPMENT_CHECKPOINT.md). Update it before work, after significant stages or architectural decisions, after blockers and testing, and before pausing or completion. Distinguish proposed, implemented, verified and approved work.

- Read [project status](PROJECT_STATUS.md), [requirements](docs/REQUIREMENTS.md), [architecture](docs/ARCHITECTURE.md) and the [backend plan](docs/BACKEND_PLAN.md). Check Git status at the root before editing and preserve unrelated work.
- Phase 0, Phase 1.6, Phase 2.1 and Phase 2.2 are accepted. Phase 2.3F covers backend remediation. Review the [remediation report](docs/PHASE_2_3_REMEDIATION.md) and use the documented clean backend install check. Phase 2.4 assignment management is approved for supervised local development. Wait for explicit approval before starting Phase 2.5, submissions, a frontend, or deployment.
- Preserve existing files and entry points under `engine/` and `ml/`. Put approved product code in the new application directories and use adapters for Phase 0 behavior.
- Keep [PROJECT_STATUS.md](PROJECT_STATUS.md) current. Distinguish checks run locally from archived results. Preserve archived benchmark outputs. Remote setup and pushes require explicit approval.

## Frozen model and verification

- Treat `ml/models/frozen_v1/` as immutable. Preserve the model, feature order, scripts, data, references, thresholds, dependencies and manifest. Retraining or replacing the model requires explicit approval.
- Run `(cd ml/models/frozen_v1 && sha256sum --check --strict SHA256SUMS)` before model integration. Block loading if integrity verification fails. Use trusted model bundles and a trusted manifest. Joblib deserialization requires trusted artifacts.
- Run Phase 0 checks from the root in Ubuntu WSL using `ml/venv/bin/python` and [ml/requirements.txt](ml/requirements.txt). The verified interpreter is Python 3.10.12. Piston runs Python 3.12.0 and C 10.2.0 independently.
- Run `ml/venv/bin/python -B ml/scripts/test_inference.py` and `ml/venv/bin/python -B ml/scripts/test_hints.py`. With the trusted local runner available, run `ml/venv/bin/python -B ml/scripts/test_core.py`. Read the reported failure counts. The held-out benchmark script writes its outputs into the archived result directory, so use an approved separate path for new runs.

## Execution, access and repository hygiene

- Use dedicated PostgreSQL runtime credentials and apply the release's schema and grants before serving requests. Keep Piston private. Execute learner code only in the approved isolated runner. Treat the privileged loopback container as a feasibility setup and complete the deployment isolation review before learner traffic.
- Derive grades from deterministic tests. Support configurable advisory Python ML feedback for controlled academic demonstrations. Default it off for unrestricted production and retain generic fallback for C and for unsupported, low-confidence or unavailable inference.
- Resolve assignment versions, tests, visibility and references on the server. Enforce authentication, resource ownership and scoped roles on protected routes. Release only permitted public evidence and aggregates.
- Follow the [authentication contract](docs/AUTHENTICATION.md). Keep passwords, access JWTs and raw refresh tokens out of logs and persistent browser storage. Use server-side session and role checks on protected operations.
- Follow the [classroom contract](docs/CLASSROOMS.md) for ownership, active membership and account lifecycle checks. Preserve enrolment history and keep raw join codes out of logs, source control and ordinary responses.
- Keep hidden evidence, reference source, learner source, credentials and sessions out of routine logs and traces. Distinguish infrastructure failures from learner verdicts and bound execution time, output and concurrency.
- Review staged names, sizes and content before committing. Keep local environments, caches, secrets, temporary files and generated logs out of Git. Retain verified Phase 0 artifacts and the historical held-out report.
