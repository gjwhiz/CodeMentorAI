# Phase 2.6 integrated review

**2026-12-14 · GO for supervised local frontend development after approval.** The diagnostic API and worker are operational. The production gates remain open. Frontend work has not started.

## Closure and implementation

Phase 2.5 was already committed at `edeecb1` with the exact requested message. The current Git diff initially contained only the two known line-ending edits in historical review documents. They were preserved. Entry primary was at 0006 with no schema drift, ready API and a running worker. No duplicate commit or remote push was needed.

Revision 0007 adds the classroom opt-in and one durable diagnosis row per completed submission. Score and test results are saved first in the grading transaction alongside the diagnostic queue entry. Diagnostic claims use PostgreSQL row locking and a 30-second fenced lease. A new owner can reclaim after expiry. Known adapter errors produce terminal generic feedback. Two expired claims exhaust the processing budget. No diagnostic path updates grading fields.

## Review and evidence

| Area | Actual result |
| --- | --- |
| Locked backend | Python 3.10.12, 42 installed pins matched, `pip check` passed. Full PostgreSQL suite **112 passed** in 46.93 seconds, with 19 new diagnostic cases and two existing upstream warnings. |
| Inference | Real adapter and live HTTP/Piston verified the fixed accumulator fixture. Model **0.1.0** returned **initialization**, prediction **0.992363**, reference similarity **0.999582**. All three hints were distinct and level 3 used a public fixture. The values are internal fixture evidence and are omitted from HTTP responses. |
| Bypass and failure | Live Python correct returned correct feedback, C wrong answer got generic feedback, and loss of the child executable was simulated during the live workflow. The failed-inference submission remained completed at score 0. Mocked cases cover timeouts, invalid output, both confidence gates, missing references and incomplete evidence. |
| Isolation and authorization | Verified the ML subprocess receives no application credentials, parser/compute limits are applied, and grade connections are released before inference. Student and teacher cross-scope reads failed. Enrolment removal revoked access. Level 3 excluded actual output, stderr, hidden inputs and expected outputs, reference source, and internal model data. |
| Integrated fixes | Rejected potentially truncated internal output instead of using it for numerical features. Serialized finalization with classroom opt-out so a committed opt-out suppresses in-flight advisory publication. Tests verify expired and duplicate claims, old-version reference binding, no checked-out worker connection during inference, immutable scores, and safe generic fallback. |
| PostgreSQL | Disposable migration round trip 0006 → 0007 verified historical diagnosis backfill, readiness and no schema drift. Primary backup restore matched 18 table inventories and row fingerprints. Primary is at **0007 (head)** with no schema drift and refreshed grants. |
| Primary services | API health, readiness, Swagger and OpenAPI returned 200. Four diagnostic routes were registered and a hint read without credentials returned 401. The worker was observed polling through the restricted runtime database role. Operator ML is **off** in both running services. No primary test data was written. |
| Phase 0 | Inference **15/15**, hints **36/36**, grading **18/18**, frozen SHA-256 **13/13**. No changes under engine/ or ml/, to the lock, or to the existing Piston container. |

The Git-ignored, mode-0600 pre-0007 backup is `backend/tmp/backups/primary-pre-0007-20261214T110338Z.dump`, 60,137 bytes. Its SHA-256 is `6babd4d29738027de9b08add3bbcdcc81f26fcd57e268999e3bfe672727d42a8`. The disposable restore and automated test databases were removed.

## Remaining gates

The benchmark remains independent synthetic evidence (69.39% classification accuracy, 0.6759 macro F1, 86.11% displayed diagnostic accuracy, 68% coverage). It establishes no learner outcomes. The local adapter runs under the existing worker OS account and concurrency remains process-local. Production requires separate runner isolation, retention, dependency remediation, shared-module follow-up, sustained multi-worker qualification and continued LOW-01 classroom regression monitoring.

See [API contracts](DIAGNOSTICS.md) and the [development checkpoint](DEVELOPMENT_CHECKPOINT.md). Phase 2.6 changes are unstaged and uncommitted.
