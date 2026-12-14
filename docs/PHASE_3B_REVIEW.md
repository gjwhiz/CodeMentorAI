# Phase 3B integrated review

## Scope and recovery

Phase 3A is approved at `f171732`. Phase 3B implements the teacher and administrator workspaces in the existing React shell. The recovery retained the interrupted implementation and the unrelated historical document edits. The student application retains its original routes, memory-only access token, shared query cache clearing and refresh coordination.

Teachers can manage owned classrooms, search rosters, enrol an existing student by UUID, remove enrolments, rotate/revoke codes and configure classroom ML assistance. The assignment builder supports metadata, ordered public/hidden tests and Monaco references. Publication uses server-confirmed validation and the version history opens immutable published snapshots. Staff can inspect scoped submissions, verdicts, exact version IDs and safe diagnostic summaries. Administrators can provision, search and manage accounts, inspect rosters and academic records, and create classrooms on behalf of teachers. Assignment authoring remains teacher-only.

## Compatibility and review findings

- Administrator search adds optional `q` to the existing admin-only list. Search uses an escaped, case-insensitive literal substring of name or email before pagination. No teacher-wide account lookup was introduced. Classroom-filtered submissions add optional `classroom_id` after applying the existing scope. Tests verify authorization and safe search, including literal percent and rejected NUL input. [Authentication contract](AUTHENTICATION.md) · [Submission contract](SUBMISSIONS.md)
- The original Chromium isolation check navigated to login before logout had settled. Isolation now uses a separate browser context and the original teacher independently verifies the sign-in page on logout. The classroom edit assertion targets the saved paragraph, avoiding ambiguity with the form textarea.
- Editing unrelated assignment metadata could truncate deadline seconds in the minute-resolution form. The payload preserves an unchanged server deadline. Staff lists now show version IDs, verdicts and passed/failed counts alongside score and status.
- Join codes are displayed only from the generation response in local component state. Administrative passwords live in masked form fields, are cleared after success and have no persistent browser store. Consequential actions prompt for confirmation. The backend retains account, role, ownership, publication and membership checks.

## Reproduced evidence

| Check | Observed result |
| --- | --- |
| Frontend | TypeScript and ESLint passed. Vitest 12/12. Production build passed with the existing lazy Monaco size warning. npm audit reported zero vulnerabilities. |
| PostgreSQL backend | 113/113. Two upstream deprecation warnings. |
| Chromium | Full suite passed 3/3 on disposable PostgreSQL, local FastAPI, separate grading worker and real Piston. |
| Phase 0 and frozen artifacts | Inference 15/15, hints 36/36, integrated grading 18/18, SHA-256 13/13. |
| Primary workspace | PostgreSQL 0007 at head, Alembic found no new upgrade operations. Vite, API readiness, grading worker and Piston available on the local stack. |

The management browser test provisions and edits accounts, resets a temporary password, changes account activation, verifies last-administrator and enrolled-student role restrictions, creates a classroom, edits it, manages enrolments and rotates and revokes codes. It authors and publishes Python/C versions through Piston, confirms that an edited test invalidates validation and that an actual wrong-answer validation blocks publication, forks a private draft, opens its published predecessor, and exercises student join, Monaco submission, worker grading and progressive hints. It verifies that students see neither the draft nor hidden fixtures or reference source, and that a second teacher cannot access the classroom. It also checks administrator roster, submission detail and teacher-only assignment controls. The original student workflow verifies cross-tab refresh, logout, idempotent submission, ML opt-in/generic guidance and mobile navigation.

Screenshots with disposable data are in `frontend/tmp/e2e/` and ignored by Git. Management files are `admin-accounts.png`, `teacher-overview.png` and `assignment-publication.png`.

## Limits and recommendation

Staff identify students and version snapshots using authorized UUIDs. Historical submitted source is outside the API contract. Dashboard counts and deadlines describe bounded result sets. Advanced analytics, recommendations and exports are deferred. Chromium and a narrow emulated viewport were exercised. Firefox, Safari, physical devices and screen-reader workflows remain unverified. Individual backend rules such as concurrent validation and publication races are covered by the PostgreSQL suite.

**GO for supervised local Phase 4 planning after Phase 3B approval.** Production qualification is subject to the existing gates for retention, dependency remediation, runner isolation, shared-module coupling and sustained multi-worker verification.
