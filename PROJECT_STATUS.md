# CodeMentorAI project status

**2026-12-12 · Phase 0, Phase 1.6 and Phase 2.1 accepted · Phase 2.2 verified locally, pending review**

## Completed milestones

| Milestone | Evidence |
| --- | --- |
| Phase 0 execution and grading feasibility | The local Piston runner handled Python 3.12.0 and C 10.2.0. Nine direct cases covered ordinary execution, input, error and timeout behavior. Core integration passed **18/18** checks. |
| Phase 0 inference and hints | Frozen Python Random Forest candidate v0.1.0 with 34 ordered structural features. Inference passed **15/15** checks and the hint engine passed **36/36**. All **13/13** frozen SHA-256 entries verified. |
| Phase 0 environment and review | Ubuntu 22.04.5 on WSL2, Python 3.10.12 and Docker 29.10.1. All 19 ML dependency pins matched the venv and `pip check` passed. The user accepted the initial verification. |
| Phase 0 held-out evaluation | Evaluation and evidence are archived. The evaluation missed several acceptance targets. Model quality remains open for learner-facing diagnosis. |
| Phase 1.6 project foundation | Documented product requirements, application design, backend sequence and artifact policy. Established the local `main` repository and initial source/evidence baseline. The `docs/` directory was empty before this work. The user approved Phase 1.6. |
| Phase 2.1 backend and database foundation | FastAPI, isolated dependencies, private PostgreSQL, Pydantic settings, SQLAlchemy, Alembic, and automated tests. Accepted and recorded in local checkpoint `81db790`. |
| Phase 2.2 authentication and RBAC | Administrator provisioning, Argon2id passwords, short-lived JWTs, refresh rotation and replay revocation, active-account and role enforcement, audit events, and a restricted API database role. Implementation changes are uncommitted. |

## Phase 2.1 verification

- PostgreSQL 17.12 was healthy on `127.0.0.1:55432` with a named volume. SQLAlchemy queried the configured PostgreSQL database. Alembic applied revision `0001`, reported it as head, and detected no pending schema changes. The baseline creates Alembic's version table before domain tables are added.
- FastAPI served Swagger UI and OpenAPI on `127.0.0.1:8000`. Both health probes returned 200. When the new PostgreSQL service was stopped, liveness stayed at 200 and readiness returned a redacted 503. Readiness recovered to 200 when PostgreSQL returned, and the migration revision persisted.
- Automated backend tests passed **6/6** against actual PostgreSQL. The Python 3.10 test environment reported upstream FastAPI/OpenTelemetry and Starlette/HTTPX deprecation warnings. All 34 installed dependency pins matched the backend lock and `pip check` passed.
- Phase 0 regressions passed again for inference **15/15**, hints **36/36**, core grading **18/18**, and frozen SHA-256 **13/13**. The `engine/` and `ml/` digest matched the baseline. Piston retained its container ID, start time, restart count, and loopback port.

## Phase 2.2 verification

- PostgreSQL 17.12 was healthy on loopback. Alembic revision `0002` added users, refresh sessions, token digests, audit events and shared login counters. The disposable PostgreSQL migration test upgraded, downgraded to `0001`, and upgraded again. `alembic check` passed.
- A live loopback HTTP smoke test with a disposable PostgreSQL database completed temporary login, password change, admin listing, refresh and logout. It verified admin denial before password change and bearer rejection after logout.
- Backend tests passed **25/25** on PostgreSQL. Coverage includes all three login roles, failure and abuse handling, JWT validation, CSRF and cookies, revocation, concurrent last-admin protection, CLI provisioning, audit confidentiality and the existing health suite. Two upstream dependency deprecation warnings remain on Python 3.10.
- Alembic uses the PostgreSQL bootstrap identity for this local deployment. The API uses a separate role that cannot create schema objects or read audit rows. The reusable runtime and migration connection settings preserve the local-only binding.
- Phase 0 checks passed again for inference **15/15**, hints **36/36**, core grading **18/18**, frozen SHA-256 **13/13**, and the original `engine/` and `ml/` digest.

## Actual held-out benchmark

The [archived log](ml/results/independent/benchmark_log.txt), [per-submission results](ml/results/independent/benchmark_results.csv) and [confusion matrix](ml/results/independent/confusion_matrix.csv) record 69 valid submissions out of 70. The ten named held-out problem families are separate from the frozen reference families. One erroneous leap-year submission passed every test, failed benchmark validity and was excluded from classification accuracy. The Phase 0 verification used the archived benchmark and ran the smoke suites locally.

| Metric | Archived result | Target |
| --- | --- | --- |
| Classification accuracy on 49 valid supported errors | 69.39% | 80% · missed |
| Macro F1 on valid supported errors | 0.6759 | 0.75 · missed |
| Overall displayed diagnostic accuracy | 86.11% | 90% · missed |
| Supported diagnosis coverage | 68.00% (34/50) | 70% · missed |
| Correct submissions accepted | 10/10 | 10/10 · met |
| Unsupported errors assigned `unknown` | 8/10 (80%) | 80% · met |

Among accepted supported diagnoses, 31/34 were correct (91.18%). That figure uses a narrower denominator than overall displayed accuracy. Variable-update recall was 3/10. The roughly 97.7% accuracy in the earlier structural experiment describes its own experiment data. The curated held-out sample is small. The frozen candidate is Python-only, reference-dependent and optional. C, unsupported and low-confidence cases receive generic feedback. Grading remains deterministic. Configurable advisory ML hints are a core feature for controlled academic demonstrations. Keep advisory ML disabled by default for unrestricted production and retain generic fallback feedback.

## Open concerns

| Concern | Implication |
| --- | --- |
| Identity deployment | HTTPS, signing-key rotation, trusted proxy limits, and audit and session retention need a deployment policy. Staff MFA and outbound email are deferred. |
| Current Piston deployment | The verified container is loopback-bound, privileged and uses a mutable image tag. Learner traffic requires approved private runner isolation, pinned deployment and resource controls. |
| Blocking prototype execution | The integrated driver calls Piston serially per case and lacks an aggregate deadline or typed infrastructure errors. Bound work in the grading worker. |
| Inference and language drift | The loader modifies process-global imports and reference state. The Phase 0 parser is Python 3.10 while Piston executes Python 3.12. Isolate the loader and test syntax compatibility and fallback. |
| Grading and data disclosure | Define output comparison, error precedence, hidden-result projection, staff visibility and source retention. Resolve tests and references from trusted assignment versions. |
| Missing product source documents | Phase 1.6 docs derive from the accepted audit and workspace evidence. Confirm assignment scope, privacy policy and production deployment constraints with the project owner. |

## Remaining work

1. Review Phase 2.2. The next proposed milestone is versioned assignments and deterministic grading with a private Piston adapter. See the [backend plan](docs/BACKEND_PLAN.md).
2. Add the submission API, durable worker jobs and PostgreSQL-backed CI.
3. Integrate configurable advisory inference and progressive hints. Verify generic fallback and hidden-data boundaries.
4. Build the frontend against the reviewed API contract. Verify performance, recovery, access controls and runner isolation before opening a pilot.
