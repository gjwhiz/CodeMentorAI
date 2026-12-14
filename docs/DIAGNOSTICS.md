# Diagnostics and progressive hints

Phase 2.6 adds advisory feedback to saved [submission results](SUBMISSIONS.md). Grades remain deterministic. A completed grade may be returned while the diagnosis is still processing.

## HTTP contracts

All paths are relative to `/api/v1` and use the existing bearer authentication, error envelope, and no-store policy.

| Method and path | Response |
| --- | --- |
| `GET /submissions/{id}/diagnostic` | 200 with `status` (`processing`, `available`, `fallback`, or `unavailable`), nullable `category`, and boolean `advisory`. |
| `GET /submissions/{id}/feedback` | 200 with the diagnostic fields and the level 1 hint projection. |
| `GET /submissions/{id}/hints/{level}` | 200 with diagnostic fields plus `level` (1–3), nullable `message`, nullable `evidence`, and `next_hint_available`. An invalid level returns 422. |
| `GET /classrooms/{id}/ml-assistance` | Owning teacher or administrator reads `enabled`, `operator_enabled`, and `effective`. |
| `PUT /classrooms/{id}/ml-assistance` | Owning teacher sets the classroom gate with JSON `{"enabled":true}` or `false`. Returns the gate projection. Archived classrooms cannot be changed. |

Students see only their own submissions with current classroom membership. Owners and administrators use the same safe diagnostic projection for their authorized scopes. Accounts, bearer sessions and temporary-password requirements are checked by the existing authentication path. Missing or scoped-out resources return 404. A role barred from a policy action receives 403.

Pending grades and queued/running diagnoses are `processing`. A terminal grading infrastructure failure is `unavailable`. Correct and deterministic execution outcomes are `available`; a correct result returns a success message with no further guidance. An accepted ML category is `available` with `advisory:true` and a “Possible issue” hint. `fallback` provides generic guidance for disabled, unsupported, incomplete, low-confidence and inference failure cases. API responses omit internal reasons, scores, reference IDs and worker fields.

Level 1 explains a likely area to review, level 2 narrows debugging, and level 3 may include the bounded input and expected output of one failed public test. It omits captured stdout/stderr and reference source across all levels. Hidden tests contribute via the saved aggregate only. Levels can be fetched and repeated in any order without regrading, re-running inference, or storing a progression cursor.

## Opt-in and execution

Set `ML_ASSISTANCE_ENABLED=true` for **both** the API and worker in a supervised local demonstration and restart them. The default is false. The classroom gate also defaults to false. Only eligible Python wrong answers with both gates active at processing time can invoke inference. Disabling the classroom gate suppresses a pending result if the change commits before diagnostic finalization. It does not retract an already saved advisory outcome. No ML is used for correct, C or deterministic execution-error cases. Jobs processed while disabled retain their generic feedback.

The grading transaction inserts one diagnostic row after the score and case outcomes are ready. Revision 0007 backfills completed historical submissions. The worker processes diagnoses independently, with a 30-second database lease, a unique per-claim token, and a maximum of two claims after interruptions. A known subprocess error becomes a terminal generic fallback on the first attempt. The grading record is already committed. After a short transaction captures the exact published version and its passing current-generation references, the worker releases the connection before making the inference call. Finalization rejects stale claims. The worker never executes learner code for diagnosis.

The child uses the separate existing ML venv at `ml/venv/bin/python` with isolated Python import mode, explicit trusted paths, no shell, and a minimal environment without application credentials. The request carries bounded JSON with source, the selected version’s reference sources, and internal expected/actual values and execution/pass flags. It omits test inputs and stderr. Responses carry bounded metadata, not source. The adapter rejects malformed outputs, scores that do not meet the frozen **0.50** prediction and **0.70** reference similarity thresholds, and unrecognized categories.

Limits per invocation are 1.5 MiB request, 4 KiB output, 12 seconds elapsed time, 8 seconds soft CPU (9 hard), 1.5 GiB address space, 8 MiB stack, no core dumps, at most 20 tests and three references, and 20,000 characters per source. The child uses a single native compute thread. The checked-in digest pins the manifest and the frozen loader checks all 13 entries before deserializing the trusted artifact. No new model or backend package is installed.

The existing benchmark is independent synthetic evidence: 69.39% classification accuracy, macro F1 0.6759, 86.11% displayed diagnostic accuracy and 68% coverage. It provides no measured performance on real students. Production remains gated on runner isolation, retention, dependency remediation, and sustained multi-worker testing. The subprocess is a local resource boundary within the existing OS account.
