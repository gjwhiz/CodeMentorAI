# CodeMentorAI development checkpoint

## Approved baseline

CodeMentorAI helps students practice Python and C in teacher-owned classrooms. The intended product combines versioned programming exercises, deterministic grading with private tests, and progressive hints. A frozen Python diagnostic model is advisory and intended for controlled academic demonstrations. Goal and quality evidence are in [requirements](REQUIREMENTS.md) and [project status](../PROJECT_STATUS.md).

The approved stable commit is `76e1256` on `main`. The worktree was clean on entry. Phase 0 proved execution, grading, and hints. Phase 1.6 set up the repository. Phase 2.1 delivered the backend and database. Phase 2.2 added provisioned accounts, Argon2id, JWT access, server-side revocation, and session rotation. Phase 2.3 added classrooms, membership and join codes, then passed audit remediation and final review. Scope is supervised local development.

The modular FastAPI backend uses SQLAlchemy, Alembic, PostgreSQL 17, and a dedicated restricted runtime role. Ubuntu WSL uses backend Python 3.10.12 in `backend/tmp/r2-venv` (42 locked pins), PostgreSQL at `127.0.0.1:55432` (primary revision 0004), FastAPI at `127.0.0.1:8000`, and private Piston at `127.0.0.1:2000` (Python 3.12.0 and C 10.2.0). Local secrets stay in the ignored `backend/.env`. The separate ML venv and frozen artifacts remain under `ml/`.

Previously verified against the stable commit: backend 68/68, inference 15/15, hints 36/36, integrated grading 18/18, frozen SHA-256 13/13. The [final review](PHASE_2_3_FINAL_REVIEW.md) records evidence and unresolved deployment gates. These results precede this implementation.

## Phase 2.4 approved scope

Versioned assignments are required before submissions can resolve a stable exercise and grade against server-owned tests. Teachers create and manage assignments only in their active classrooms, with metadata, concept tags, draft versions, ordered public and hidden cases, staff-only references, validation, publishing, cloning and archiving. Admins have read oversight. Active classroom members read published snapshots and public examples through an explicit student schema. Drafts, hidden evidence, validation details, and reference source remain staff-only. Verify current account/session and membership and scope every nested identifier to its parents.

Add six SQLAlchemy models and migration 0005 with constraints and scoped indexes. Store metadata on version snapshots so future drafts cannot mutate published content. Proposed lifecycle keeps archived content readable to current members, blocks writes on archived parents and treats deadlines as informational until submissions exist. Publish only with public and hidden tests and at least one currently validated reference. Use short database locks on mutations, bind runner outcomes to the captured configuration, and recheck current permission and configuration before persisting. Release database locks and connections while executing through private Piston. Use explicit source/input/output, runtime, concurrency and aggregate workload limits, retaining the existing 128 KiB request ceiling and Phase 0 limits of 20 tests and 20,000 source characters.

Sequence: schema and migration, scoped lifecycle and projections, bounded runner adapter and validation, PostgreSQL/API tests and live disposable smoke, then evidence and handoff. Acceptance requires lifecycle and role/confidentiality tests, concurrent edit/publish/validation coverage, invalid input and runner failure tests, real Python and C runner validation, disposable migration round trip, full locked suite, Phase 0 checks and unchanged Piston and protected trees. Document exact contracts in ASSIGNMENTS.md.

Restrictions: preserve authentication and classrooms, prior migrations and audit evidence, engine/, ml/, private services, system and ML interpreters and lock. No primary database reset, Piston recreation, external AI, frontend, submissions, workers, ML integration, Phase 2.5, commit or push. Retain M-05 retention, M-07 backend-only Python migration and advisory resolution, remaining L-02 refactor, production runner isolation, and sustained multi-worker verification as gates. Extract shared logic only where needed.

## Status and resume instructions

Approved scope above. Proposed implementation only at this checkpoint. Created this handover before application edits. No Phase 2.4 tests or schema changes yet. No known implementation blockers at entry.

Resume in Ubuntu WSL from the repository root. Read AGENTS.md, this file, PROJECT_STATUS.md, README.md and the linked architecture, backend plan, classroom contract and prior review. Run `git status --short --branch` and `git log -1 --oneline`. Preserve work in progress. Use `cd backend && tmp/r2-venv/bin/python -B -m pytest -q -p no:cacheprovider` for tests against disposable PostgreSQL fixtures. Never apply a test downgrade to the primary database. Verify `alembic current` separately against the primary. Run `ml/venv/bin/python -B ml/scripts/test_inference.py`, then test_hints.py and test_core.py from the root, and `(cd ml/models/frozen_v1 && sha256sum --check --strict SHA256SUMS)`. Update this file after each major stage, decision, blocker, test run, and before pause or review. Review and approve Phase 2.4R before any later milestone.

### Schema stage implemented

Added six assignment models and generated revision 0005 against the 0004 baseline. Version snapshots own metadata, tests, references and ordered tags. A partial unique index permits one open draft. Composite foreign keys bind reference languages to their version. Bounded position/slot constraints cap tests, references and tags in PostgreSQL. Primary remains at 0004. Migration execution and API verification are pending.

### Lifecycle and runner implemented

Added classroom-scoped assignment routes, explicit student and staff serializers, read-only admin oversight, bounded editable draft resources and version lifecycle. Assignments inherit classroom membership and archive access rules. Writes take the account-policy lock shared, then the classroom row lock. PostgreSQL triggers additionally protect published rows and children. Validation captures immutable test/reference values in a short transaction, runs a bounded private Piston batch outside database transactions, and rechecks the current session and draft generation before storing outcomes. The known audit schema has a user-only target column, so assignment events record the actor and classroom without using that column. The runtime grants and readiness revision were updated together. Verification is pending.

### Regression feedback and correction

The initial pre-existing suite run passed 64 and failed 4. A readiness recovery fixture reapplied the migration after downgrade but did not reprovision grants on the recreated 0005 tables. This correctly returned 503 and affected later readiness tests in the same disposable database. Updated the fixture to restore runtime grants after upgrading. The initial new assignment suite passed 10/10 including actual HTTP and Python/C runner calls. Re-running the combined suite after the fixture correction and transport deadline hardening.

## Phase 2.4 handover for review

**Implemented and verified on 2026-12-14.** Phase 2.4 scope was approved for supervised local development. Implementation changes are uncommitted and ready for Phase 2.4R review. Review approval is pending.

| Check | Observed result |
| --- | --- |
| Backend interpreter and dependencies | Python 3.10.12, all 42 installed pins match the existing lock, `pip check` passed. |
| Full backend suite | **79 passed** in 23.23 seconds, including 11 assignment cases. Two existing upstream deprecation warnings. |
| Live HTTP and real runner | A real loopback Uvicorn server used disposable accounts/classroom and PostgreSQL. Published exercises after actual Python 3.12.0 and C 10.2.0 passes on public and hidden cases. A second Python reference failed both cases and remained failed. Student HTTP detail omitted hidden inputs and reference source. |
| Concurrency and security | Verified edit/publish serialization, discard of stale validation during editing, deactivation during a running validation, cross-classroom and nested ID rejection, roster removal, SQL immutability, archived parents, confidential student projections and request limits. Runner timeout and outage outcomes were exercised with deterministic mocks. |
| PostgreSQL | Disposable upgrade to 0005, downgrade to 0004, re-upgrade to 0005, `alembic check` and readiness 200 under reprovisioned runtime grants passed. The primary was checked separately and remains at **0004** without assignment tables. Revision 0005 is needed before serving the new application against it. |
| Phase 0 | Inference **15/15**, hints **36/36**, integrated grading **18/18**, frozen artifacts **13/13**. No Git changes under engine/ or ml/. |
| Piston | Container `b877dfc9dd97`, start `2026-12-14T09:59:44.223967448Z`, restart count 0, port `127.0.0.1:2000` throughout. |
| Git / hygiene | HEAD `76e1256` on main, Phase 2.4 changes unstaged. No change to historical reviews or prior migrations. No matches to actual local configured secrets or generated environment/cache/dump/log artifacts in the 21 changed and untracked reviewable files. |

### Files changed

- Implementation: `backend/src/codementorai/assignments/` (ORM, validation schemas, service, and runner), `backend/src/codementorai/api/v1/assignments.py`, and application route registration in `main.py`.
- Database: `backend/migrations/versions/0005_assignment_management.py`, Alembic model registration in `backend/migrations/env.py`, and runtime grants and revision checks in `db/permissions.py` and `db/readiness.py`.
- Tests: `backend/tests/test_assignments.py`, fixtures in `conftest.py`, and existing migration/readiness test updates in `test_auth.py`, `test_classrooms.py`, and `test_remediation.py`.
- Documentation: [assignment contract](ASSIGNMENTS.md), this checkpoint, AGENTS.md, README.md and PROJECT_STATUS.md.

### Review and resume

Use the commands above to reproduce the evidence. Start with the migration and PostgreSQL immutability triggers, then review classroom scoped permissions, the staff/student projections and the split validation transaction. Keep developer workflow on disposable PostgreSQL during Phase 2.4R. For an approved rollout to a chosen persistent database, verify a recoverable backup, apply `alembic upgrade head` and `codementorai configure-local-runtime` with the backend venv, then verify readiness and assignment access. A downgrade to 0004 drops assignment data. The primary was intentionally left untouched by that rollout.

No implementation blockers remain for review. Outstanding gates include M-05 retention and cleanup, M-07 backend dependency remediation, remaining L-02 coupling, production runner isolation, and sustained multi-worker testing. The validation semaphore is process-local. Confirm safe cross-process capacity and cancellation behavior before expanding use. Submissions, durable jobs, learner grading, ML integration, the frontend and Phase 2.5 remain deferred.

## Accelerated Phase 2.4 closure and Phase 2.5

Approved for supervised local use. Preserve the independent review and its checkpoint. Entry HEAD is `1f30bd0`, which already records Phase 2.4 source and review. Two independent-review files have pre-existing line-ending changes and will be left alone. Primary initially expected at 0004. Verify against the running database.

Close Phase 2.4 by inspecting its diff and LOW-01, backing up the primary privately, restoring into disposable PostgreSQL, migrating primary to 0005, refreshing grants, checking schema drift and restarting FastAPI from the existing lock. Verify health, readiness, Swagger and assignments. Create the requested local closure checkpoint without staging unrelated files or pushing.

Phase 2.5 will add durable student submissions and asynchronously grade Python/C through the existing loopback Piston. Use FastAPI, PostgreSQL/SQLAlchemy, Alembic 0006, a separate Python polling worker and API polling. No external brokers, WebSockets or ML inference. Add immutable source and exact published-version binding, transactional submission/job creation, idempotent acceptance, student admission/deadline and queue limits, and owner/teacher/admin read scope with explicit projections. Grade ordered immutable tests, preserve private evidence for future Phase 2.6, keep hidden data and internal failures out of student views. Use bounded execution and leases, SKIP LOCKED, attempt fencing and retries, and atomic outcome persistence without transactions across runner calls.

Sequence: close 2.4, implement schema and API, worker and Piston integration, then targeted audit and remediation. Verify PostgreSQL round trip, admission and confidentiality, real HTTP and real Python/C, concurrent claims, stale attempts and interruption, Phase 0 and hashes, and full locked tests. After disposable verification back up and restore-test primary again, migrate to 0006, refresh grants and verify API and worker availability. Stop and record state if rollout fails. Document API, worker, review, exact resume steps and actual evidence. Leave 2.5 uncommitted. Preserve engine/, ml/, frozen artifacts, dependency lock, Piston, primary data and deployment gates. No frontend, public deployment, retraining, external AI, remote push, or Phase 2.6.

### Phase 2.4 verified and closed

No material unresolved assignment issue was identified in the reviewed change and independent findings. LOW-01 is tracked in PROJECT_STATUS.md. A private mode-0600 archive `backend/tmp/backups/primary-pre-0005-20261214T103947Z.dump` (24,946 bytes, SHA-256 `4897f47e9b857998dda55fd65dd6c4c5d9b854a1547177b36d6bbdc2d4caac33`) restored into a disposable database with matching row fingerprints for nine tables. The backup wrapper initially inherited shell input and consumed subsequent commands. Primary remained at 0004 until the migration was run separately. Primary then verified at **0005 (head)**, no drift and refreshed grants. FastAPI from the locked environment served health, readiness, Swagger and OpenAPI (all 200), with the assignment route present and protected (401 without a token). Source was already in `1f30bd0`. The local closure commit records these findings and excludes the two pre-existing line-ending edits.

### Phase 2.5 implementation stage

Added 0006 and three related tables, submission acceptance/list/status/results, and the single-slot worker. New admission takes a short queue-policy advisory lock and a classroom row lock, uses the database clock and binds the current published version. A unique per-student key replays even after archival/deadline, subject to current access. Queue claims and finalization are fenced by a random token and database-clock expiry. The worker releases its session before Piston calls. Internal evidence is bounded and excluded from student/staff HTTP responses. Phase 0 scoring remains percent of passed ordered tests. The API and local worker use the existing dedicated runtime database role with added table grants. Primary is still at 0005 pending disposable verification. Test and integrated review work follows.

### Integrated Phase 2.5 review stage

Reviewed admission serialization, replay binding, role and membership projections, exact-version foreign keys and snapshots, lease and retry transitions, finalization fencing, bounded runner I/O, migration reversibility on disposable data, and runtime grants. Added an active queue index that excludes finished jobs by clearing their eligibility timestamp, tightened validation of runner stage signal types, and added an actual interrupted claim process test alongside parallel claims and restarted worker tests. The first submission suite run passed 12/12. Full suite verification after these changes is pending. API and worker documentation are in SUBMISSIONS.md and GRADING_WORKER.md.

### Final review correction and primary migration

The integrated suite passed 92/92, including a killed disposable worker followed by lease expiry and successful restart. Phase 0 returned 15/15 inference, 36/36 hints, 18/18 integrated grading and 13/13 frozen hashes. The primary backup before 0006 restored with matching fingerprints for 15 tables. The primary is at 0006 with no drift, refreshed grants, a healthy API, and a worker polling as the restricted runtime role. No primary demo rows were written. The archive initially had mode 0644 within a private mode-0700 directory. Corrected the archive to 0600 and verified its digest.

A final read-consistency pass identified a READ COMMITTED window in which a running summary could be combined with newly committed case results. Corrected the results projection to return no cases for a non-completed summary. Added a regression that retains a running snapshot while another transaction finalizes the job. Re-running the full suite and restarting the API before reporting completion.

## Phase 2.5 handover and exact resume

**Implemented and verified locally, awaiting final approval.** Phase 2.4 is locally closed at `7ae34ae` on `main`. That is the latest stable local checkpoint. Phase 2.5 source and docs are unstaged, and the two historical independent review files retain their pre-existing line-ending changes. No push.

- Source within `backend/src/codementorai/submissions/` implements models, schemas, authorization/query service and worker. The `api/v1/submissions.py` router is registered in `main.py`. The existing assignment runner returns bounded internal execution evidence and keeps the assignment validation response contract.
- Schema and rollout changes are `backend/migrations/versions/0006_durable_submissions.py`, Alembic metadata registration, the assignment-version composite key, and the readiness/grants maps. Test additions are `test_submissions.py` plus shared fixture and Alembic expectation updates.
- [Submission contracts](SUBMISSIONS.md), [worker operation](GRADING_WORKER.md) and [integrated review](PHASE_2_5_REVIEW.md) accompany README.md and PROJECT_STATUS.md updates.
- Final full backend suite **93 passed**, 14 submission/worker cases, two existing upstream warnings. Python 3.10.12 and all 42 pins match, `pip check` passed. Real HTTP and Python/C grade-and-poll passed. Lease interruption, recovery, stale rejection, enrolment, hidden evidence, atomicity, limits and migration covered. Phase 0 **15/15**, **36/36**, **18/18**, hashes **13/13**. Protected trees and Piston were unchanged.
- Primary is **0006 (head)** with no schema drift and refreshed runtime grants. Verified restoration of `backend/tmp/backups/primary-pre-0006-20261214T104904Z.dump` in disposable PostgreSQL before migration. API at `127.0.0.1:8000` and the grading worker were left running. The primary queue was empty. Disposable database fixtures were cleaned up.

Resume from Ubuntu WSL. Read the current AGENTS.md, this checkpoint and the integrated review, then run `git status -sb` and `git log -1 --oneline`. Preserve existing file changes. From backend/, run `tmp/r2-venv/bin/python -B -m alembic current`, `tmp/r2-venv/bin/python -B -m alembic check`, and `tmp/r2-venv/bin/python -B -m pytest -q -p no:cacheprovider` with the private PostgreSQL and Piston services available. Restart only missing local processes using the README and worker runbook. Use disposable PostgreSQL for destructive migration and concurrency reproduction. Review the uncommitted changes and wait for explicit approval before committing Phase 2.5 or starting Phase 2.6. Keep LOW-01 and existing deployment gates open.

## Phase 2.6 diagnosis and hints

Approved for supervised local development. Entry HEAD `edeecb1` already has the exact requested Phase 2.5 checkpoint message and content. Verified primary 0006 without drift, readiness 200, and a running grading worker. The two independent-review documents have only pre-existing line-ending changes. Leave those untouched. Preserve prior evidence and do not push.

Objective: use the frozen Python diagnostic model and three-level hint engine in the submission workflow without altering deterministic grades. Correct submissions bypass ML. C uses generic or deterministic feedback, and execution errors use deterministic diagnosis. Eligible Python wrong answers may receive advisory feedback only when operator and owning-teacher configuration permit controlled demonstrations. Default off. Keep 0.50 prediction and 0.70 reference similarity thresholds. Synthetic held-out benchmark: 69.39% classification accuracy, 0.6759 macro F1, 86.11% displayed diagnostic accuracy and 68% coverage. This is synthetic evidence.

Sequence: review committed Phase 2.5 and authored policy, add diagnostic persistence and an isolated model adapter, integrate detached durable processing after grading, implement scoped feedback and hints, exercise real and mocked workflows, review/fix, verify migrations on disposable PostgreSQL, restore-test a primary backup, migrate and verify API/worker, document and stop. Use revision 0007, one durable diagnostic row per completed submission, bounded attempts with expiring claim tokens, and atomic enqueue with grade persistence. Inference runs outside transactions using the exact immutable version's current-generation passing references and internal evidence. No code re-execution. Missing evidence, unsupported cases, subprocess outages and rejected values yield generic fallback. Hint levels are stateless views of the saved diagnosis. Reuse the existing hint engine with a public-only evidence projection and exclude raw stdout/stderr and reference data from responses. Preserve current membership, ownership, scoped teacher and read-only admin oversight, session/account checks and temporary-password restrictions.

Acceptance: test routing and fallback cases, confidence/similarity, timeout, invalid outputs, duplicate and stale claims, exact snapshot, score preservation, disabled config, hint levels, confidentiality, access and migration round trip. Run real adapter and live HTTP grading/hints for Python wrong/correct, C generic and ML failure. Run complete PostgreSQL suite, Phase 0 tests, all 13 hashes and verify unchanged Piston/protected trees. Record actual results, exact resume commands and remaining risks. Deliver DIAGNOSTICS.md, PHASE_2_6_REVIEW.md, README and status. No model retraining, hosted AI, dependency upgrades, changes to engine/ or ml/, database reset, Piston recreation, frontend, public deployment, push or Phase 2.6 commit. Retain all deployment and LOW-01 gates.

### Phase 2.6 implementation stage

Implemented revision 0007, classroom opt-in and independent diagnostic leasing, the isolated resource-limited ML adapter, and authorized diagnostic/feedback/hint views. Grade finalization creates the diagnostic row atomically, then the worker processes one diagnostic after a grading iteration. The worker rechecks classroom opt-out before committing an ML result. The frozen manifest is pinned to its existing SHA-256. The child verifies all bundle entries before loading, receives a clean environment, and emits bounded metadata. The backend rechecks both frozen thresholds before accepting an advisory category. Direct real-adapter smoke produced advisory initialization, prediction 0.992363 and similarity 0.999582 for the controlled accumulator example. These are internal fixture outputs. Existing grading and health tests and the new end-to-end and failure tests are being verified. Primary remains 0006 at this stage.

### Integrated review and verification stage

The first focused diagnostic suite passed 18/18. A live loopback workflow used real Python and C Piston grading and the production frozen adapter. The Python wrong answer received the actual advisory initialization result at all three progression levels. Correct Python bypassed inference, C received generic feedback, and a simulated missing child preserved the score while returning fallback. During review, added a detached-session assertion during inference, a fallback for potentially truncated output, and serialization of finalization against classroom opt-out. The corrected full suite and primary migration are pending. Draft contracts are in DIAGNOSTICS.md.

### Phase 2.6 verified and ready for approval

The final PostgreSQL suite passed **112/112** in 46.93 seconds with two upstream warnings, including 19 diagnostic cases. Phase 0 passed **15/15**, **36/36**, **18/18**, and frozen SHA-256 **13/13**. Live HTTP and real Piston used the actual model adapter for the controlled accumulator fixture (advisory initialization, confidence 0.992363, similarity 0.999582). It also verified correct Python, generic C, and a simulated missing child with a preserved grade. The protected trees, dependency lock and Piston remained unchanged.

A private pre-0007 backup restored successfully with matching fingerprints for 18 tables. Primary 0007 is now head, no drift and refreshed runtime grants. The primary API and restricted-role worker are running with operator ML off. API probes, Swagger, OpenAPI, route registration and anonymous hint rejection passed. All end-to-end records were disposable. Review fixed truncated-output eligibility and serialized advisory finalization with opt-out.

Files changed: diagnostic ORM, adapter, subprocess bridge and queue in `backend/src/codementorai/diagnostics/`; API projections and policy in `api/v1/diagnostics.py`; route registration, configuration and example, classroom model, worker integration, readiness and grants; Alembic metadata and `0007_submission_diagnostics.py`; focused diagnostics tests and existing migration fixtures; DIAGNOSTICS.md, PHASE_2_6_REVIEW.md, README.md, PROJECT_STATUS.md and this checkpoint. Phase 2.5 remains the latest stable checkpoint `edeecb1`. Phase 2.6 is unstaged. Preserve the unrelated review line endings and do not push.

Resume from the repository root in Ubuntu WSL. Read AGENTS.md and this checkpoint, then check `git status -sb` and `git log -1 --oneline`. From backend/, verify `tmp/r2-venv/bin/python -B -m alembic current`, `tmp/r2-venv/bin/python -B -m alembic check` and `tmp/r2-venv/bin/python -B -m pytest -q -p no:cacheprovider`. Run the Phase 0 commands above from the root. Use test databases for migration reversals and demo data. For a supervised local ML demo, enable `ML_ASSISTANCE_ENABLED` in both the API and worker, restart them, and opt in as the owning teacher. Restore operator defaults after demonstration. See DIAGNOSTICS.md for contracts, bounds and fallback rules. GO for supervised local frontend development after approval. Do not start it automatically. Retain all production gates.
