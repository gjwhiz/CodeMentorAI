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
