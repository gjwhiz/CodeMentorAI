# Assignment API

Phase 2.4 provides classroom-scoped assignment authoring, immutable published versions, and reference validation. Send a bearer access token from the [authentication API](AUTHENTICATION.md). Responses include `Cache-Control: no-store`.

## Roles and lifecycle

- An active teacher may manage assignments only in a classroom they own. Administrators may read assignment and grading configuration across classrooms. Editing, validation, publication and archiving require the owning teacher.
- An active student with a current classroom membership can read published versions only. Classroom and nested resource ownership is checked server-side. Unsupported roles on writes receive 403. Unknown, inaccessible or mismatched IDs receive 404. A student who loses membership loses assignment access. An assignment with no published version is invisible to students.
- A new assignment starts at draft number 1. Staff list/detail select the newest version. Student list/detail select the newest published version. Historical published versions stay available to authorised members. Search applies to the selected visible version. Publication requires at least one public test, one hidden test and a reference that passed every test for the current configuration.
- Fork an existing published version when no draft exists. The new draft copies metadata, concepts, cases and reference source with new child IDs. Validation starts pending. Previous published snapshots are immutable, including through direct PostgreSQL updates and deletes. An assignment's current archive status is independent of snapshot publication.
- Archive is permanent in this API. Archived assignments and archived classrooms stay readable under existing membership rules. An archived assignment rejects all version and child mutations. An archived classroom rejects assignment mutations and new assignments. Repeated assignment archive calls in an open classroom return the existing archive timestamp.
- Deadlines are timezone-aware metadata. Past deadlines are accepted and have no effect on read, validate or publish permissions. Future submission policy will define enforcement.

## Routes

Root `/api/v1/classrooms/{classroom_id}/assignments`. Below, `A` is `/{assignment_id}` and `V` is `/{assignment_id}/versions/{version_id}`. Every ID is a UUID.

| Method and path | Input and success response |
| --- | --- |
| `POST /` | Assignment metadata and optional `tags`. Returns 201 with staff detail for draft 1. |
| `GET /` | Optional `q` (literal case-insensitive title substring), `archived`, `limit`, and `offset`. Returns 200 with an array of assignment summaries. |
| `GET A` | Returns 200 with the latest visible version detail for the caller's role. |
| `GET A/versions` | Optional `limit` and `offset`. Returns 200 with version summaries, newest first. |
| `GET V` | Returns 200 with student or staff version detail. Staff detail includes the ordered tests and references for management. |
| `PATCH V` | Sparse metadata and/or tags update. Null clears only `starter_code` or `deadline`. Returns 200 with staff detail. Remove references before changing the draft language. |
| `POST V/tests` | Full test body with `position`, `visibility`, `input`, `expected_output`. Returns 201 with test and UUID. |
| `PUT V/tests/{test_id}` | Replaces the test fields. Returns 200 with the updated test. |
| `DELETE V/tests/{test_id}` | Removes a draft test, returning 204. |
| `POST V/references` | JSON `source_code`. The version supplies the language. Returns 201 with reference and UUID. |
| `PUT V/references/{reference_id}` | Replaces `source_code` and returns 200 with the reference. |
| `DELETE V/references/{reference_id}` | Removes a draft reference, returning 204. |
| `POST V/validate` | Runs every reference against every configured test. Returns 200 with generation, each reference ID and status, and each case position and verdict. Failed reference executions appear in the response and cannot count towards publication. |
| `POST V/publish` | Checks current validation and case visibility in the write transaction. Returns 200 with published staff detail. |
| `POST V/fork` | Creates a new draft from the selected published snapshot and returns staff detail with 201. |
| `POST A/archive` | Returns 200 with the archived assignment summary. |

Metadata keys are `title`, `description`, `language` (`python` or `c`), `difficulty` (default `beginner`, or `intermediate` or `advanced`), `learning_objectives`, `input_format`, `output_format`, `constraints`, `starter_code`, `deadline` and `tags`. Creation requires the title, description and language. The four optional text notes default to empty. Starter code and the deadline default to null. Tags default to an empty ordered list.

Summaries contain assignment/classroom/version IDs, title, version number, language, difficulty, lifecycle status, deadline, publication time and archive time. Student detail adds the problem statement and instructions, learning objectives, starter code, tags, snapshot timestamps and public examples. Staff detail additionally includes creator ID, configuration generation, complete tests and references with effective validation status and timestamp. Student serializers use an explicit field set and a public-only test query. Student and staff summaries omit grading data.

Errors follow the common API envelope and request-ID conventions. Use 409 for immutable/archived resources, conflicts at a test position, exhausted reference slots, an existing draft when forking, incomplete publication prerequisites, or stale validation. Input/schema errors return 422 and an oversized body returns 413. Busy validation returns 429 with `Retry-After`. Unavailable Piston, malformed upstream results and exhausted execution budgets return redacted 503 responses. Case verdicts are `passed`, `wrong_answer`, `compile_error`, `runtime_error` and `timeout`. Raw stdout, stderr, source and test fixture data never appear in validation reports or routine audit events.

## Limits and execution

| Resource | Limit |
| --- | --- |
| Request body | Existing 128 KiB HTTP limit, including JSON overhead |
| Title / description | 160 / 12,000 characters |
| Learning objectives, input format, output format, constraints | 4,000 characters each |
| Starter code / reference source | 20,000 characters each |
| Test input and expected output | 8,000 characters each |
| Tests | 20, unique positions 1–20 |
| References | 3 per version |
| Concept tags | 12 unique lowercase slugs, up to 40 characters each |
| Pagination | Limit 1–100, default 50. Offset 0–10,000. |
| Search | 120 characters |
| Runner | Loopback Piston only. Python 3.12.0 and C 10.2.0. Up to 60 serial executions per batch, one batch per API process. |
| Runtime budgets | Compile 10 s / 256 MiB, run 2 s / 128 MiB, response at most 128 KiB, per-call transport at most 15 s within a 45 s batch budget |

The adapter appends a newline to stored stdin and compares trimmed stdout with trimmed expected output, matching the Phase 0 integrated driver. Piston execution is synchronous and intended for a single supervised local API process. A timed-out transport request can leave a Piston execution running until Piston's own limits apply. Multiple API processes would each have their own validation slot. Cross-process capacity enforcement, sustained load qualification and private production runner isolation remain deployment gates.

The API coordinates writes with account policy and the classroom row lock. Before runner calls it captures a detached configuration snapshot and releases all database transactions. Before recording results it checks current session, role, classroom and version state and compares the captured generation. Case, reference and language edits advance that generation. Descriptive metadata and concept tags leave execution unchanged. Database triggers also guard published snapshots and children. Lifecycle audit events use actor and classroom fields from the existing insert-only audit table.

## Migration and verification

Revision 0005 adds the six assignment tables, constraints, indexes and immutability triggers. On a chosen development database, use `alembic upgrade head` and then `codementorai configure-local-runtime` before starting the Phase 2.4 API. Readiness checks the revision and runtime grants. Downgrade to 0004 drops assignment data. Exercise downgrades on disposable databases only.

From `backend/`, run `tmp/r2-venv/bin/python -B -m pytest -q -p no:cacheprovider` with existing PostgreSQL and Piston healthy. Assignment tests include disposable PostgreSQL, live loopback HTTP and real Piston validation for both languages. See [development checkpoint](DEVELOPMENT_CHECKPOINT.md) for observed results and the primary database state.
