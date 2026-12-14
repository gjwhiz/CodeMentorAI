# Phase 2.4 Independent Validation Review

**Date:** 2026-12-14
**Review role:** Independent senior engineering, architecture, QA and application security review
**Implementation role:** Not adopted; application source and migrations were not modified
**Final decision:** GO for supervised local Phase 2.4 development

## Executive summary

The Phase 2.4 implementation satisfies the reviewed local-development scope in the independently exercised surface. No confirmed Critical or High finding was discovered. The assignment lifecycle, nested authorization, student projection, publication generation checks, PostgreSQL immutability, migration readiness, real Piston Python/C execution and clean locked environment were verified.

Production deployment remains outside scope and is blocked by existing gates: M-05 retention, M-07 backend dependency remediation, L-02 shared-module coupling, private production runner isolation and sustained multi-worker qualification.

One Low test-suite observation was transient: a full suite run failed once in an existing classroom code test, then passed in isolation and on a second full run. It was not reproduced consistently and does not establish an implementation defect.

## Scope and limitations

Reviewed:

- Approved requirements and architecture
- Phase 2.4 assignment contract
- Assignment models, schemas, routes and services
- Alembic 0005 and runtime grants/readiness
- Existing and new automated tests
- Real PostgreSQL-backed tests and real loopback Piston cases
- Clean disposable venv installation
- Frozen ML checks and protected-tree/Git state

Not performed:

- Public or multi-user deployment testing
- Sustained multi-worker validation
- External proxy, TLS or CSRF deployment testing
- Exhaustive malformed Piston HTTP-response injection
- Primary database migration or primary database data mutation
- Any engine, model or Piston reconfiguration

## Repository snapshot

- HEAD: `76e1256` on `main`
- Working tree at entry: Phase 2.4 implementation and documentation were modified/untracked and unstaged
- Primary PostgreSQL: revision `0004`
- Piston: existing loopback container remained unchanged
- Engine and ML source: no diff; frozen SHA-256 checks passed
- Working tree restored to its entry unstaged/untracked posture after the audit

## Requirements compliance

| Area | Result | Evidence |
|---|---|---|
| Classroom-scoped staff authoring | Pass | Teacher ownership and classroom locking; nested IDs scoped to parent |
| Student published-only reads | Pass | Student query filters unpublished versions and public tests |
| Hidden/reference confidentiality | Pass | Explicit staff/student schemas and public-only test projection |
| Version snapshots | Pass | Version metadata and child snapshot records |
| Draft immutability lifecycle | Pass | Draft edit and published trigger enforcement |
| Publication prerequisites | Pass | Public, hidden and current passing reference checks |
| Stale validation rejection | Pass | Generation capture and recheck under edit context |
| Fork and archive behavior | Pass | New drafts preserve snapshots; archived assignment/classroom writes denied |
| Account/session rechecks | Pass | Shared account lock and authenticated-user rechecks during validation |
| Runner bounds | Pass | 45-second batch, 15-second calls, response size and semaphore limits |
| Migration/readiness | Pass | 0005 round trip and runtime grant tests passed |

## Architecture assessment

The implementation follows the approved modular-monolith boundaries. [Assignment validation](/home/georgy/CodeMentorAI/backend/src/codementorai/api/v1/assignments.py:169) releases database transactions before execution and reopens a transaction to persist results, matching the intended split transaction. [Publication](/home/georgy/CodeMentorAI/backend/src/codementorai/api/v1/assignments.py:199) rechecks configuration and visibility in the write context.

[The runner](/home/georgy/CodeMentorAI/backend/src/codementorai/assignments/runner.py:111) bounds source count, response size and batch/call deadlines. The process-local semaphore is explicitly qualified as single-process capacity control; cross-process capacity remains a deployment limitation.

[Revision 0005](/home/georgy/CodeMentorAI/backend/migrations/versions/0005_assignment_management.py:18) adds constraints and two database immutability trigger families. [The student/staff view](/home/georgy/CodeMentorAI/backend/src/codementorai/assignments/service.py:138) is based on explicit role-dependent fields and public test selection, rather than stripping fields after a shared staff response.

## Source findings

No confirmed source defect required remediation for supervised local progression.

### LOW-01: One transient full-suite classroom failure

- **Affected component:** Classroom join-code/access regression suite
- **Source:** [test_pre_removal_code_cannot_restore_access](/home/georgy/CodeMentorAI/backend/tests/test_classrooms.py:225)
- **Expected behavior:** The suite and isolated test should be consistently reproducible.
- **Observed behavior:** One full run returned 78 passes and one failure, with teacher join-code generation unexpectedly 401. The test passed alone and the second full run passed 79/79. The clean-install suite also passed 79/79.
- **Supporting evidence:** Failure did not recur under the same PostgreSQL-backed environment.
- **Root cause:** Not established; possible suite-fixture or session-state interaction.
- **Impact:** No confirmed application defect or confidentiality/security impact.
- **Recommendation:** Preserve and rerun this test in sustained CI ordering; investigate only if it recurs.
- **Blocks progression:** No

## Independent functional test results

The existing suite independently covers:

- Teacher and student role boundaries
- Cross-owner and nested-ID isolation
- Draft metadata/test/reference editing
- Public and hidden confidentiality
- Deactivation during validation
- Stale validation after edit
- Edit/publish races
- Publication, fork and archive lifecycle
- Deadlines, input limits and migration downgrade/re-upgrade
- Real HTTP and Piston Python/C validation

The suite uses real PostgreSQL and real Piston for the live assignment test. Mocked Piston outcomes are used for deterministic failure/status branches and concurrency barriers.

## Security findings

No confirmed unauthorized assignment read or write was found in the exercised surface. [Nested assignment loading](/home/georgy/CodeMentorAI/backend/src/codementorai/assignments/service.py:40) scopes classroom, assignment and version relationships before projection. Student detail excludes hidden test data and reference source.

Existing H-01 through H-03 regressions were preserved:

- H-01 lock and clean installation: passed
- H-02 revision and grant readiness: passed
- H-03 128 KiB request boundary: covered by existing suite

No credentials, tokens or hidden fixture values were written into this report.

## Database and migration results

The full suite exercised revision 0005 and a 0004 downgrade/re-upgrade, `alembic check`, runtime grant reprovisioning and direct SQL immutability. The primary database was not migrated and remains at **0004**.

Constraints and immutability:

- Required title/description and bounded metadata
- Allowed language/difficulty/visibility values
- Unique version numbers and open drafts
- Unique test positions
- Reference slot limits and three-reference maximum
- Composite reference language foreign key
- Published version and child trigger protection

No schema drift was reported by the existing suite or clean-install suite.

## Execution engine validation

The suite exercised real Piston with correct Python and C references, an incorrect Python reference, both public and hidden cases and live HTTP publication/confidentiality. Piston errors, timeout/outage/malformed-result behavior are covered by deterministic runner tests and the existing application test doubles.

Piston remained at container `b877dfc9dd97`, start time `2026-12-14T09:59:44.223967448Z`, restart count `0`, and loopback port `127.0.0.1:2000`. The container remained privileged and uses the existing mutable latest image tag, so production runner isolation is unchanged and blocked.

## Automated test quality assessment

The suite contains meaningful database-state, HTTP status, confidentiality, role, nested-scope, concurrency and migration assertions. It passed 79/79 on the standard venv and 79/79 in the clean disposable venv.

Limitations:

- Runner outage and malformed payload branches are mostly mocked or adapter-level, not sustained real-outage HTTP qualification
- Cross-process semaphore behavior is not tested
- The first observed transient classroom failure is not yet explained by a recurring CI run
- Direct malformed Piston and timeout branches were not exhaustively independently injected

## Regression results

| Check | Result |
|---|---|
| Full backend suite, repeated | 79/79 passed |
| Clean disposable install | 79/79 passed |
| pip check | Passed |
| Phase 0 inference | 15/15 passed |
| Progressive hints | 36/36 passed |
| Integrated grading | 18/18 passed |
| Frozen SHA-256 | 13/13 passed |
| Engine/ML fingerprint diff | No diff |
| Primary Alembic revision | 0004, unchanged |

## Dependency and environment assessment

- Backend interpreter: Python 3.10.12
- Backend pip: pip 26.3
- Lock: 42 exact pins installed in clean environment
- Dependency check: `No broken requirements found`
- Existing warnings: FastAPI/OpenTelemetry and Starlette/HTTPX upstream deprecation warnings
- Remaining M-07: dnspython 2.8.0 under Python 3.10 and its unresolved deployment advisories

## Untested and accepted risks

- Sustained multi-worker load and cancellation
- Process-crossing validation semaphore capacity
- Production Piston isolation and pinned image/resource policy
- Piston malformed real HTTP payloads and transport outages under sustained load
- External ingress proxy and TLS behavior
- M-05 retention and cleanup
- M-07 dependency/interpreter remediation
- L-02 shared audit/rate-limit coupling

## Final recommendation

**GO — supervised local Phase 2.4 development may proceed.**

No unresolved Critical or High finding was confirmed. Hidden grading information remained confidential in the exercised student projections, version immutability and stale-validation behavior passed, migration and runtime grant gates passed, the complete backend suite passed reproducibly, and frozen ML integrity remained unchanged.

This GO is only for supervised local development. It does not approve production deployment or learner traffic.
