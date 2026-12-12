# Classroom API

Phase 2.3 supports one responsible teacher per classroom, classroom archiving, teacher-managed enrolment and student self-enrolment. Accounts must already exist. Multiple teachers, ownership transfer, bulk enrolment, announcements, assignments and submissions are outside this milestone.

## Access

Use the bearer access token from the [authentication API](AUTHENTICATION.md). Classroom routes check the caller's current account, session and role in PostgreSQL. Users with a temporary password must change it before accessing classrooms.

| Role | Scope |
| --- | --- |
| Admin | Administer and view all classrooms. Supply an active teacher's ID when creating a classroom. |
| Teacher | Create their own classrooms and manage only classrooms they own. |
| Student | Read classrooms with a current membership, including archived classrooms. Join with a valid code. Roster and join-code management are unavailable to students. |

A direct lookup outside the caller's classroom scope returns 404. Operations unavailable to the caller's role return 403. An archived classroom remains readable to authorized users. Archive blocks edits, new enrolments and code generation. Authorized managers can still remove members and revoke codes.

## Endpoints

All paths below are relative to `/api/v1/classrooms`. List responses are arrays.

| Method and path | Request and result |
| --- | --- |
| `POST /` | `name`, `subject`, `semester`, `academic_year`, optional `description` and `teacher_id`. The academic year is the starting calendar year, from 1900 to 2200. A teacher defaults to their own ID. Returns 201. |
| `GET /` | Lists accessible classrooms. `q` matches a case-insensitive literal substring in name or subject. Optional `archived` filters archived status. |
| `GET /{id}` | Reads one accessible classroom. |
| `PATCH /{id}` | Updates name, subject, semester, academic year or description. Set description to null to clear it. |
| `POST /{id}/archive` | Sets the archive timestamp and revokes join codes. Repeats return the same archive timestamp. |
| `GET /{id}/members` | Lists current members with enrolment actor, timestamp and account status. `include_removed=true` includes historical records. `q` matches student name or email. |
| `POST /{id}/members` | Adds an existing active `student_id`, returning 201. A duplicate active membership returns 409. |
| `DELETE /{id}/members/{student_id}` | Closes the current enrolment, records who removed the student, and returns 204. |
| `POST /{id}/join-code` | Generates a new code and revokes the previous one. The optional `expires_in_hours` defaults to 24 and accepts 1–168. Returns 201 with `code` and `expires_at`. |
| `DELETE /{id}/join-code` | Revokes the classroom's code and returns 204. |
| `POST /join` | An active student submits `code` in the JSON body. Returns 200 with the classroom. Repeating a valid join for an existing member returns the same classroom without creating another enrolment. |

Both lists accept `limit` (1–100, default 50) and `offset` (0–10,000, default 0). Invalid, expired and revoked codes all return `404 join_code_unavailable`. Classroom state or ownership can make a code unavailable. A removed student cannot rejoin with a code issued before their removal. A manager may enrol them again or share a fresh code. The join route limits attempts to 10 per student and 40 per peer address in a five-minute window. A blocked attempt returns 429 and `Retry-After`.

## Lifecycle and security

- Deactivating a teacher preserves classroom ownership, revokes their join codes, and blocks new enrolments and code generation in their classrooms. Admin oversight continues. Reactivation allows the teacher to generate fresh codes.
- Deactivating a student preserves enrolment history and active membership records, while [authentication](AUTHENTICATION.md) immediately blocks account access. Reactivation restores classroom access when the membership remains current.
- A teacher cannot change role while they own an unarchived classroom. A student cannot change role while they have any active membership, including in an archived classroom. Archive the classrooms or close the memberships first. Historical records continue to refer to the same accounts.
- A code is generated using Python's cryptographic randomness. Only its digest is stored, and only the generation response contains the raw value. Code responses use `Cache-Control: no-store`. Audit events record fixed actions and actor, target and classroom IDs. They omit raw codes, digests and request payloads. [Python secrets](https://docs.python.org/3/library/secrets.html).
- Writes lock the classroom for enrolment, removal, archiving and code rotation. Database constraints independently prevent duplicate active memberships and multiple unrevoked codes. Shared transaction locks coordinate classroom writes with account changes. [PostgreSQL locking](https://www.postgresql.org/docs/17/explicit-locking.html), [PostgreSQL partial indexes](https://www.postgresql.org/docs/17/indexes-partial.html), [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
- Migration `0003` creates the classroom and audit structures. Revision `0004` adds database-coordinated code issuance and removal markers under the classroom row lock. Existing unrevoked codes are revoked during the upgrade because their historical order is unknown. Regenerate codes for active classrooms. A downgrade to `0003` preserves classrooms/memberships and drops the order markers. It does not revive codes. For local upgrades, run `alembic upgrade head` and `codementorai configure-local-runtime`. Downgrading to `0002` drops classroom data, so exercise rollback on a disposable database.
