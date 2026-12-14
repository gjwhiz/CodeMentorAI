# CodeMentorAI project status

**2026-12-14 · Phase 0, Phase 1.6, Phase 2.1 and Phase 2.2 accepted · Phase 2.3 approved at `76e1256`, Phase 2.4 approved and closed locally at `7ae34ae`, Phase 2.5 accepted at `edeecb1`, Phase 2.6 accepted at `94affa5`, Phase 3A approved at `f171732`, Phase 3B approved at `f77c3b3`, Phase 4 approved at `9e41ea8`, Phase 5 verified for supervised local review**

## Completed milestones

| Milestone | Evidence |
| --- | --- |
| Phase 0 execution and grading feasibility | The local Piston runner handled Python 3.12.0 and C 10.2.0. Nine direct cases covered ordinary execution, input, error and timeout behavior. Core integration passed **18/18** checks. |
| Phase 0 inference and hints | Frozen Python Random Forest candidate v0.1.0 with 34 ordered structural features. Inference passed **15/15** checks and the hint engine passed **36/36**. All **13/13** frozen SHA-256 entries verified. |
| Phase 0 environment and review | Ubuntu 22.04.5 on WSL2, Python 3.10.12 and Docker 29.10.1. All 19 ML dependency pins matched the venv and `pip check` passed. The user accepted the initial verification. |
| Phase 0 held-out evaluation | Evaluation and evidence are archived. The evaluation missed several acceptance targets. Model quality remains open for learner-facing diagnosis. |
| Phase 1.6 project foundation | Documented product requirements, application design, backend sequence and artifact policy. Established the local `main` repository and initial source/evidence baseline. The `docs/` directory was empty before this work. The user approved Phase 1.6. |
| Phase 2.1 backend and database foundation | FastAPI, isolated dependencies, private PostgreSQL, Pydantic settings, SQLAlchemy, Alembic, and automated tests. Accepted and recorded in local checkpoint `81db790`. |
| Phase 2.2 authentication and RBAC | Administrator provisioning, Argon2id passwords, short-lived JWTs, refresh rotation and replay revocation, active-account and role enforcement, audit events, and a restricted API database role. Accepted and recorded in checkpoint `4f126da`. |
| Phase 2.3 classroom management | Single-teacher classrooms, scoped reads and writes, enrolment history, rate-limited hashed join codes, archiving and classroom audit events. Classroom implementation, audit, remediation and final verification are recorded in commit `76e1256`. |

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

## Phase 2.3 verification

- PostgreSQL 17.12 applied classroom migration `0003` and Alembic found no schema drift. Tests upgraded, downgraded to `0002` and upgraded again on a disposable database. User records survived the downgrade.
- Backend tests passed **45/45**, including the 25 existing tests and 20 new classroom cases. Coverage includes role and object scope, account deactivation, role-change conflicts, duplicate and concurrent enrolment, removal, archival, code secrecy, expiration, regeneration and throttling.
- A live loopback HTTP run on a disposable database verified creation, denied unscoped reads, code enrolment, denied student roster access, removal, denial of a pre-removal code and archival. The main local database was left without smoke-test accounts or classrooms.
- Phase 0 regressions passed for inference **15/15**, hints **36/36**, core grading **18/18** and frozen SHA-256 **13/13**. The `engine/` and `ml/` tree digest matched the original baseline. Piston retained its container ID, start time, restart count and loopback port.

## Phase 2.3F verification

- Reproduced the original dependency, readiness, input, request-size and outage findings and recorded their dispositions in the [remediation report](docs/PHASE_2_3_REMEDIATION.md). The [original audit](docs/PHASE_2_3_REVIEW.md) is unchanged.
- Installed 42 exact lock pins in a fresh disposable backend venv. Interpreter and pip paths were verified, `pip check` passed, and the full PostgreSQL-backed suite passed **68/68**.
- A disposable loopback run passed **153 HTTP assertions**. Database outage, outdated revision and missing grants returned readiness 503 with subsequent recovery. Oversized declared and chunked requests returned 413 and invalid text/offsets returned 422. Alembic 0004 passed an upgrade, downgrade and re-upgrade; prior membership history was preserved.
- Phase 0 checks reran successfully with inference **15/15**, hints **36/36**, core grading **18/18** and frozen hashes **13/13**. The engine and ML tree and Piston deployment matched their baselines.

## Phase 2.3R2 final operational verification

- Created a private, Git-ignored pre-migration backup and restored it into a disposable database before upgrading the primary. Primary Alembic is **0004 (head)** with no schema drift and verified least-privilege runtime grants. All eight original data tables matched their pre-migration zero row counts.
- The corrected Python 3.10.12 backend environment passed `pip check` and **68/68** PostgreSQL tests. Primary Swagger, OpenAPI, liveness and readiness returned **200**. Disposable TCP HTTP verification passed **74** status/request-ID assertions and an additional expected concurrent enrolment **409**. Demonstration records were cleaned up.
- Phase 0 reran successfully with inference **15/15**, hints **36/36**, grading **18/18** and checksums **13/13**. The engine and ML fingerprint and Piston deployment matched their baselines.
- **GO recommendation for supervised local Phase 2.4 after approval.** [Final review](docs/PHASE_2_3_FINAL_REVIEW.md). M-07 remains a deployment gate. Python 3.12 wheel/metadata assessment found a compatible candidate with patched dnspython, pending actual interpreter and application validation. No upgrade was performed.

## Phase 2.4 assignment management

- Implemented classroom-scoped authoring, staff-only grading configuration, bounded reference validation, immutable publication, version cloning and archive behavior. Students see published versions and public examples while actively enrolled. [API contract](docs/ASSIGNMENTS.md).
- **79 backend tests passed** in the existing Python 3.10.12 environment with all 42 pins matching and two upstream deprecation warnings. Disposable live HTTP verified publication and confidentiality after real Python 3.12.0 and C 10.2.0 Piston execution. A deliberately incorrect Python reference failed both configured cases.
- Alembic **0005** passed a disposable upgrade, downgrade and re-upgrade with no detected schema drift. Reprovisioned runtime grants passed readiness. The primary database remains at **0004** and has no assignment tables.
- Phase 0 regressions passed for inference **15/15**, hints **36/36**, integrated grading **18/18** and frozen hashes **13/13**. No changes to engine/, ml/ or Piston. The approved Phase 2.3 checkpoint is still HEAD. Phase 2.4 changes remain uncommitted for review. [Development checkpoint](docs/DEVELOPMENT_CHECKPOINT.md).

## Phase 2.5 submissions and grading

- Implemented durable, idempotent student submissions and separate PostgreSQL-backed grading with leased attempts and fenced result writes. Real loopback HTTP verified Python and C publication-to-results workflows against Piston using disposable data. [API contract](docs/SUBMISSIONS.md), [worker runbook](docs/GRADING_WORKER.md).
- Final locked suite **93 passed** on PostgreSQL, including 14 submissions and worker cases. Verified abandoned-lease recovery, protection against stale attempts, isolated projections and no database transaction during runner calls. Phase 0 **15/15**, **36/36**, **18/18** and frozen SHA-256 **13/13** passed.
- Primary backup restored before upgrade. Primary now at **0006**, no schema drift, grants refreshed. API probes/Swagger/OpenAPI returned 200 and a restricted-role worker was polling the primary. All tests that created submissions used disposable databases. [Integrated review](docs/PHASE_2_5_REVIEW.md).
- Implementation remains uncommitted for final approval. Existing deployment gates and the LOW-01 classroom backlog item remain open. Phase 2.6 has not started.

## Phase 2.6 diagnostics and progressive hints

- Implemented advisory frozen Python diagnosis after deterministic grading, durable diagnostic processing, and scoped progressive hint views. Controlled use requires operator and classroom opt-in. Correct code bypasses ML, and C and unavailable inference use safe generic or deterministic guidance. [Diagnostic contract](docs/DIAGNOSTICS.md)
- Full locked PostgreSQL suite **112 passed**, with 19 diagnostic cases. Live Piston and HTTP verified actual model feedback for a Python wrong answer, correct Python feedback, C fallback and grade preservation during simulated adapter unavailability. Phase 0 remained **15/15**, **36/36**, **18/18** and **13/13** hashes.
- Primary backup restored before upgrade. Revision **0007** is head without schema drift. Runtime grants, API and worker were verified. Operator ML is off in the running primary services. Phase 2.6 remains uncommitted and frontend work has not started. [Integrated review](docs/PHASE_2_6_REVIEW.md)

## Phase 3A student frontend

- Implemented the React/TypeScript student workspace, authentication and responsive role shells, enrolment, assignments, Monaco coding, actual grading and submissions, and progressive AI Mentor feedback. Teacher and administrator management screens are deferred. [Frontend guide](docs/FRONTEND.md)
- Verified reproducible dependency installation, audit, type check, lint, production build, **9/9** frontend tests and **2/2** Chromium workflows. Real browser tests used disposable data and actual Python and C Piston grading. [Integrated review](docs/PHASE_3A_REVIEW.md)
- Minimal backend compatibility guard binds new browser requests to the displayed published version under the existing admission lock. Existing clients can omit the field. Backend **112/112**; Phase 0 **15/15**, **36/36**, **18/18**, and hashes **13/13**. Primary revision remains **0007** and local frontend, API and worker are operational. Phase 3A was approved and committed locally at `f171732`.

## Phase 3B teacher and administrator workspaces

- Implemented classroom and enrolment management, assignment authoring and publication, staff submission oversight, and administrator accounts and academic oversight. Account search and classroom submission filters extend existing scoped routes. Primary PostgreSQL remains at **0007**.
- Verified locally with disposable Chromium workflows and real Python and C Piston grading. Frontend **12/12**, Chromium **3/3**, PostgreSQL backend **113/113**, inference **15/15**, hints **36/36**, integrated grading **18/18**, frozen hashes **13/13**. TypeScript, lint, production build and npm audit passed. [Integrated review](docs/PHASE_3B_REVIEW.md)

## Phase 4 academic analytics

- Added student progress and concept evidence, personalised practice, teacher classroom analytics, aggregate administrator oversight and scoped CSV exports. PostgreSQL derives the metrics from existing records and remains at revision **0007**. [Metric and API guide](docs/ANALYTICS.md)
- Verified **115/115** PostgreSQL backend, **13/13** frontend and **3/3** Chromium tests. Inference **15/15**, hints **36/36**, integrated grading **18/18** and frozen checksums **13/13**. TypeScript, lint, production build and dependency audit passed. [Integrated review](docs/PHASE_4_REVIEW.md)

## Phase 5 final system verification

- The local API and worker run on isolated CPython 3.12.16 and the patched 40-pin backend lock. PostgreSQL remains at **0007** with no drift. The previous backend environment remains available for rollback.
- Added scoped historical source and bounded operational retention. Corrected stale progress on return from grading and split the analytics route from the initial bundle.
- Verified **120/120** PostgreSQL backend, **13/13** frontend, **3/3** Chromium and **1/1** Firefox smoke. Inference **15/15**, hints **36/36**, integrated grading **18/18**, frozen hashes **13/13**. WebKit lacked host libraries. [Phase 5 review](docs/PHASE_5_REVIEW.md)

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
| Classroom deployment | Ownership transfer, multiple teachers, bulk enrolment and announcements are outside Phase 2.3. Retention for classroom audit history, membership history and expired code digests needs a deployment policy. |
| Identity deployment | HTTPS, signing-key rotation, trusted proxy limits, and audit and session retention need a deployment policy. Staff MFA and outbound email are deferred. |
| Current Piston deployment | The verified container is loopback-bound, privileged and uses a mutable image tag. Learner traffic requires approved private runner isolation, pinned deployment and resource controls. |
| Blocking prototype execution | The integrated driver calls Piston serially per case and lacks an aggregate deadline or typed infrastructure errors. Bound work in the grading worker. |
| Inference and language drift | The loader modifies process-global imports and reference state. The Phase 0 parser is Python 3.10 while Piston executes Python 3.12. Isolate the loader and test syntax compatibility and fallback. |
| Grading and data disclosure | Define output comparison, error precedence, hidden-result projection, staff visibility and source retention. Resolve tests and references from trusted assignment versions. |
| Missing product source documents | Phase 1.6 docs derive from the accepted audit and workspace evidence. Confirm assignment scope, privacy policy and production deployment constraints with the project owner. |

## Deferred remediation backlog

- M-05 · Bounded operational retention and a distinct role are implemented. Approve schedules and educational retention before unattended or pilot use.
- L-02 · Before a third domain shares audit and rate limiting, extract neutral primitives while preserving commit/rollback and authorization behavior.
- M-07 · The active 3.12 backend lock patches the prior dnspython advisories. Keep the original lock for supervised local rollback, and continue periodic advisory checks before deployment.

## Remaining work

1. Review Phase 5 for supervised local final demonstration preparation. Preserve the production deployment gates.
2. Add repeatable PostgreSQL-backed CI and deployment qualification.
3. Verify performance, recovery, access controls and runner isolation before opening a pilot.

### Phase 2.4 independent review follow-up

- LOW-01 · Backlog. `test_pre_removal_code_cannot_restore_access` produced one unexpected teacher 401 during join-code generation. It passed in isolation and in subsequent standard and clean runs. Root cause is unconfirmed. Track recurrence under sustained CI and capture session/fixture state if it recurs. [Independent review](docs/PHASE_2_4_INDEPENDENT_REVIEW.md).

- Operational closure verified on 2026-12-14. Restore-tested the private primary backup, applied 0005, restored the dedicated runtime grants, and confirmed no schema drift. The locked primary API returned 200 for health, readiness, Swagger and OpenAPI. Its assignment route denied anonymous requests.
