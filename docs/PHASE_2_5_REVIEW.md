# Phase 2.5 integrated review

**2026-12-14 · GO for supervised local review and use.** Phase 2.5 is implemented and verified locally. Final approval and commit remain pending. Phase 2.6 is outside scope.

## Phase 2.4 closure

Reviewed the independent result and actual changes in `1f30bd0`. No unresolved material assignment defect surfaced. The intermittent classroom test (LOW-01) remains in the backlog with its observed 401 and subsequent passing runs. Restored the private pre-0005 dump into disposable PostgreSQL, matching nine table fingerprints. Applied 0005 to the primary, refreshed runtime grants, confirmed no schema drift, and verified FastAPI health, readiness, Swagger, OpenAPI and assignment authorization. Local closure commit `7ae34ae` records this verification. Two pre-existing independent-review file changes were line-ending only and were preserved without staging.

## Implementation and targeted review

| Area | Review evidence |
| --- | --- |
| Submission acceptance | Short transaction takes the shared account lock, admission lock, and classroom lock. A subsequent classroom scope check uses a fresh statement before resolving the assignment. A database timestamp enforces deadlines. Parallel identical requests produced one submission and one job. A forced job-insert error rolled back the flushed submission. A published new version affected new requests while key replay retained the old binding. |
| Confidentiality | Student ownership and current membership are in the selection query. A second enrolled student and a non-owning teacher both received 404 on status and results. Staff can access grading fixtures in scope. Student case SQL is public-only, and neither projection retrieves captured stdout or stderr. Authenticated access ends on unenrolment. |
| Snapshot and migration | Database trigger blocks changed submission source and version fields and requires a published version at insert. Composite keys tie language and assignment to the version and persisted case positions to that exact version. Disposable upgrade/downgrade/re-upgrade preserved assignments, passed schema drift checks, and restored required grants. Runtime cannot delete submissions or update stored case results. |
| Claim and recovery | Concurrent claimers produced a single owner. Killing a disposable worker after claim blocked recovery until lease expiry, then a restarted consumer completed with attempt count 2. A stale token and a second finalization were rejected. A failed runner stalled only that attempt, with bounded retries and a terminal infrastructure code. |
| Runner and scoring | A real loopback Uvicorn test published assignments, accepted 202s, used a separately launched worker and actual Piston, then retrieved 100% for correct Python and C. Mocked outcomes verified partial scoring, timeout/compile/runtime terminal programming verdicts, terminal infrastructure failure, and the absence of a checked-out worker connection during a blocked runner call. |
| Fix during review | With READ COMMITTED, a running response could have combined its old summary with newly committed cases. A regression holds a running snapshot while another transaction finalizes, then asserts the old snapshot has zero cases and a new completed read has the public result. The corrected API was restarted and rechecked. The queue index was narrowed to active records and the runner metadata validator rejects malformed signal fields. |

## Final evidence

| Check | Actual result |
| --- | --- |
| Locked backend | Python 3.10.12, all 42 pins matched, `pip check` passed. |
| Full backend suite | 93 passed in 34.06 seconds, including 14 submission/worker cases. Two existing upstream dependency deprecation warnings. |
| Phase 0 | Inference 15/15, hints 36/36, integrated grading 18/18, SHA-256 13/13. No changes to engine/, ml/, dependency lock, or Piston. |
| Primary database | Private pre-0006 custom archive restored with matching row inventories and fingerprints for 15 tables. Applied 0006, refreshed grants, confirmed head and no schema drift. |
| Primary API and worker | Health, readiness, Swagger and OpenAPI returned 200. Submission paths were registered and required authentication (401 without a token). A running worker connection was observed on the primary under the restricted runtime identity. The primary queue was empty. End-to-end grading used disposable data. |

The pre-0006 archive is `backend/tmp/backups/primary-pre-0006-20261214T104904Z.dump`, 46,088 bytes, SHA-256 `3b9ee4e1366ec199f5b98f5adf32b27e81e7c62f37f246fb59d50532a3ea7889`. It is in a Git-ignored directory with mode 0700 and has mode 0600. The archive briefly inherited mode 0644 within that private directory before its mode was tightened. No primary records were created by the verification. Disposable restore and test databases were removed.

## Remaining limitations

Production remains gated by retention and cleanup (M-05), backend dependency remediation (M-07), remaining shared-module coupling (L-02), private runner isolation, and sustained multi-worker qualification. The API and worker share the existing restricted local database role. Separate roles, cross-process runner capacity control, and operational supervision remain future hardening. A worker crash may repeat an execution after the lease expires. Piston client or process interruption does not cancel an in-flight run immediately. The current adapter treats ambiguous memory termination as a runtime error. No inference, hint generation or frontend work was added.

See [submission contracts](SUBMISSIONS.md), [worker runbook](GRADING_WORKER.md) and the [development checkpoint](DEVELOPMENT_CHECKPOINT.md). HEAD is `7ae34ae` on `main`, one local commit ahead of the local `origin/main` reference. Phase 2.5 changes are unstaged.
