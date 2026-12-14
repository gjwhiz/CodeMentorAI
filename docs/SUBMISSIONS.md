# Submission API

Phase 2.5 accepts student code and queues deterministic grading. Requests use the [authentication API](AUTHENTICATION.md) bearer credential. The API returns before grading. All paths are relative to `/api/v1/submissions`.

| Route | Contract |
| --- | --- |
| `POST /` | Active student only. JSON contains UUID `classroom_id`, UUID `assignment_id`, `language` (`python` or `c`), and nonblank `source_code` (up to 20,000 characters, using existing text validation). Required `Idempotency-Key` header accepts 1–80 ASCII letters, digits, dots, underscores, or hyphens. Returns 202, a submission summary, and `Location` pointing to status. |
| `GET /` | List accessible summaries, newest first. Optional `assignment_id`, `limit` 1–100 (default 50), and `offset` 0–10,000 (default 0). |
| `GET /{submission_id}` | Read a single accessible submission summary. |
| `GET /{submission_id}/results` | Read the same summary plus ordered `cases` with case position, input, expected output, and verdict. Array is empty until successful job completion. Staff additionally see case visibility. |

A summary has `id`, `assignment_id`, `version_id`, `language`, `status`, `created_at`, `completed_at`, `verdict`, `score`, `passed_tests`, `failed_tests`, and `failure_code`. Grade fields remain null until a completed grade exists. Staff summaries also have `student_id`. Responses use the existing no-store and structured error conventions.

Admission resolves the latest published version in the requested classroom and requires current membership, an unarchived classroom and assignment, matching language, and a database-clock time strictly before any deadline. A draft never determines admission. The immutable snapshot is associated with one grading job in the same transaction. Same-student retries with the same key and identical body replay the original ID, even if a new version was published or archive/deadline intervened, provided the student can still access the classroom. A valid request for a different assignment, language or source with that key returns 409. Replays return 202 regardless of the current lifecycle state.

Student admission allows up to 10 new accepted submissions from that student per rolling minute and up to three queued or running submissions per student. The total live queue limit is 100. Reject excess with 429 and `Retry-After`. Oversized HTTP bodies receive 413 at the existing 128 KiB limit. Invalid source diagnostics and language mismatch return 422. Archive/deadline conflicts return 409. Missing or unauthorized resources use 404, prohibited roles use 403, and authentication uses the existing 401 response.

Students only read their own submissions while actively enrolled. Teachers read submissions in classrooms they currently own. Administrators have read-only oversight. Archiving blocks new admissions but preserves reads for users who still have access. Removing membership blocks subsequent student access. The job continues after archival, membership removal or account changes since acceptance and versions are immutable. Teacher and administrator oversight remains available after membership removal. No student response includes hidden case data, per-hidden-case verdicts, reference code, actual output, or worker internals. Staff can read hidden fixture definitions and per-case verdicts. Captured stdout/stderr and submitted source are stored internally and omitted from these responses.

States are `queued`, `running`, `completed`, and `failed`. `completed` has a programming verdict (`passed`, `wrong_answer`, `compile_error`, `runtime_error`, or `timeout`). A memory-specific verdict is reserved until the runner can reliably distinguish it. `failed` means terminal infrastructure failure and carries the stable code `grading_unavailable`. See [grading worker](GRADING_WORKER.md) for transitions, scoring and retry policy.
