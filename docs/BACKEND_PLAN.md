# Backend implementation plan

Phase 2.1 implements the local foundation in step 1. Remaining implementation requires review and approval. The proposed stack is FastAPI, PostgreSQL, SQLAlchemy 2.x, psycopg, Alembic and a separate grading worker. The browser uses the versioned API on the same origin. [Architecture and directory layout](ARCHITECTURE.md).

## 1. Bootstrap and PostgreSQL schema

- Pin a supported Python, PostgreSQL version and backend dependencies. Keep the Phase 0 model runtime isolated until its dependency and parser compatibility are proven. Set up validated environment configuration, structured redacted logging, API versioning and health/readiness endpoints. Keep runner, migration and application credentials in the runtime environment or secret store.
- Use SQLAlchemy declarative mappings with named constraints, UUID identifiers, timezone-aware timestamps and explicit nullability. Start with synchronous psycopg and a short SQLAlchemy session per request or worker operation. Make transaction ownership explicit in service functions and release the database session while calling Piston. Configure pool and statement timeouts. [SQLAlchemy session lifecycle](https://docs.sqlalchemy.org/en/20/orm/session_basics.html).
- Use Alembic for schema changes. Set `target_metadata`, hand-review generated revisions, and run migrations with a dedicated deploy role. Use separate, least-privilege database identities for API and worker. In CI run `alembic upgrade head` on a fresh PostgreSQL database, check for schema drift with `alembic check`, and test upgrades from the previous released revision. Prefer compatible expand/backfill/contract releases for changes to deployed tables. [Alembic migration review](https://alembic.sqlalchemy.org/en/latest/autogenerate.html).
- Acceptance requires a reproducible bootstrap, one migration head, tested constraints and database permissions, and integration tests against real PostgreSQL.

| Tables | Key constraints and access |
| --- | --- |
| `users`, `roles`, `user_roles`, `sessions` | Unique normalized login, account state, explicit role grants and indexed session digest/expiry. Store password hashes only if using local identity. |
| `assignments`, `assignment_staff`, `assignment_versions` | Explicit staff relationship, unique version numbers and a validation/publish workflow. Freeze published test, runtime and reference configuration. Scope every lookup to the caller. |
| `test_cases`, `reference_solutions` | Foreign key to an assignment version, unique case order, visibility, language and resource policy. Access hidden data only through authorized authoring and grading paths. |
| `submissions`, `submission_jobs`, `submission_results` | Owner, assignment version, source, language and hash of the validated request. Use an owner-scoped unique idempotency key, a unique job and result per submission, and an index for eligible jobs. Retain verdict, public projection, score, timestamps and runtime/model provenance. |
| `audit_events` | Record administrative role and assignment publication changes with actor, action, target and time. Use redacted metadata and define retention and deletion rules before pilot. |

## 2. Authentication and scoped RBAC

Start with invite-only accounts. Confirm SSO and MFA requirements first. If local credentials are approved, use a maintained Argon2id password library, single-use expiring invitation and recovery tokens stored as digests, generic login failures and rate limits. Require staff MFA for learner-facing deployment or use an identity provider that enforces it. [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

Use an opaque random browser session ID in a host-only `Secure`, `HttpOnly`, `SameSite=Lax` cookie over HTTPS. Store only the session ID digest and server-side session metadata. Rotate at login and privilege changes, enforce idle and absolute expiry, and revoke on logout, account disablement and credential reset. Validate the origin and a session-bound CSRF token on browser mutations, including the login flow through a pre-authentication session. Keep raw credentials, session IDs and token values out of logs. [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

| Principal | Proposed permissions |
| --- | --- |
| Learner | Read authorized published assignments, create submissions, and read own results and hints. |
| Instructor | Draft, test and publish assigned material. Read only scoped learner result summaries where policy permits. |
| Admin | Manage account lifecycle, grant roles, manage assignment staff and review administrative audit events. Raw learner source and hidden grading material require a distinct, approved resource permission. |
| Grading worker | Use a private service identity for claiming jobs, reading assigned grading material, talking to Piston and storing results. It has no interactive routes. |

Centralize action and resource authorization with default deny. Apply policy to direct fetches, list filters, hint endpoints and mutations. Resolve current role and ownership server-side, use consistent 401/403/404 rules, and audit administrative changes. Test unauthenticated, cross-user, cross-assignment, expired and revoked sessions, CSRF, role changes and denial of raw evidence. [FastAPI security dependencies](https://fastapi.tiangolo.com/tutorial/security/), [OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 3. Versioned assignments and deterministic grading

- Validate assignment material against a schema and run reference solutions before publish. Use explicit case visibility, case ordering, runtime version, budgets and output comparison policy. Existing fixtures use surrounding-whitespace trimming and newline-normalized input. Document compatibility and test cases where whitespace is meaningful.
- Add a Piston adapter with a server allowlist for Python/C, per-call and overall deadlines, bounded source and response sizes, normalized runner outcomes and bounded concurrency. Keep runner credentials and URLs server-side. Prefer early completion on an assignment-wide compile failure where the runner contract permits it.
- Implement deterministic grading and distinguish compile/runtime errors, timeouts, wrong answers and passed submissions from unavailable or malformed upstream responses. Preserve error precedence in contract tests. Use a fake runner for unit tests and a known local runner for controlled integration tests.

## 4. Submission API, jobs and recovery

| Route | Phase 1 contract |
| --- | --- |
| `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` | Establish, revoke and inspect the current browser session. |
| `GET /api/v1/assignments/{id}` | Authorized published statement, examples, constraints and permitted runtimes. |
| `POST /api/v1/submissions` | Accept authorized assignment, language and source. Return `202` with ID and status URL. An idempotency key replays the original submission for the same payload and yields `409` for a different payload. |
| `GET /api/v1/submissions/{id}` | Return queued, running, completed or failed. Completed results include a learner verdict, score and allowed public cases. Failed infrastructure jobs return a stable error code and correlation ID. |
| `GET /api/v1/submissions/{id}/hints/{level}` | Return level 1–3 from completed, authorized saved results. A pending grade reports its current availability, and hint requests never start a second execution. |

Verify the current published assignment version and insert the submission and job atomically. Use a short claim transaction with PostgreSQL `FOR UPDATE SKIP LOCKED` on eligible jobs. Commit the lease and attempt token before execution. Use an expiry and bounded retries with backoff for transient infrastructure failures. Guard completion with the attempt token so an expired worker cannot replace a newer result. Recover expired leases on restart and treat runner executions as potentially repeated. Commit the final result and terminal job state together. Test races, commit rollback, dead leases, stale completion and queue backpressure. [PostgreSQL locking clauses](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE).

## 5. Frozen inference and progressive hints

- Verify the approved bundle and feature schema before startup of the diagnostic adapter. Use an isolated worker-side import/process boundary, trusted references and a bounded inference call. Keep the API and grader ready during model outages.
- Gate the candidate by configuration and assignment eligibility for controlled academic demonstrations. Keep the unrestricted production default off. Use the archived thresholds and record artifact provenance and fallback reason internally. Skip diagnostics when grading has not produced an eligible Python wrong answer. Support language-appropriate C messaging and generic hints.
- Generate hints from saved, sanitized evidence with an explicit response allowlist. Test startup failure, checksum mismatch, missing references, Python syntax drift, concurrent requests and hidden evidence across responses, hints and logs.

## 6. Pilot readiness

Verify private runner access, workload isolation, resource limits and recovery on the intended deployment. Review ownership, user provisioning, retention and incident recovery. Load-test queue backlog, deadlines and worker restart. Monitor queue age, throughput, runner errors and fallback rates without collecting submission content. Use exit-code-enforced CI and review held-out model coverage and failure cases before enabling any advisory pilot. [Project status](../PROJECT_STATUS.md).
