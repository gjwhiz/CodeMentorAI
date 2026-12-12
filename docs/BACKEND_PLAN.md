# Backend implementation plan

Phase 2.1 implemented the local foundation in step 1. Phase 2.2 implements identity and access in step 2. Phase 2.3 adds the classroom foundation. Remaining implementation requires review and approval. The proposed stack is FastAPI, PostgreSQL, SQLAlchemy 2.x, psycopg, Alembic and a separate grading worker. The browser uses the versioned API on the same origin. [Architecture and directory layout](ARCHITECTURE.md).

## 1. Bootstrap and PostgreSQL schema

- Pin a supported Python, PostgreSQL version and backend dependencies. Keep the Phase 0 model runtime isolated until its dependency and parser compatibility are proven. Set up validated environment configuration, structured redacted logging, API versioning and health/readiness endpoints. Keep runner, migration and application credentials in the runtime environment or secret store.
- Use SQLAlchemy declarative mappings with named constraints, UUID identifiers, timezone-aware timestamps and explicit nullability. Start with synchronous psycopg and a short SQLAlchemy session per request or worker operation. Make transaction ownership explicit in service functions and release the database session while calling Piston. Configure pool and statement timeouts. [SQLAlchemy session lifecycle](https://docs.sqlalchemy.org/en/20/orm/session_basics.html).
- Use Alembic for schema changes. Set `target_metadata`, hand-review generated revisions, and run migrations with a dedicated deploy role. Use separate, least-privilege database identities for API and worker. In CI run `alembic upgrade head` on a fresh PostgreSQL database, check for schema drift with `alembic check`, and test upgrades from the previous released revision. Prefer compatible expand/backfill/contract releases for changes to deployed tables. [Alembic migration review](https://alembic.sqlalchemy.org/en/latest/autogenerate.html).
- Acceptance requires a reproducible bootstrap, one migration head, tested constraints and database permissions, and integration tests against real PostgreSQL.

| Tables | Key constraints and access |
| --- | --- |
| `users`, `refresh_sessions`, `refresh_tokens`, `auth_audit_events`, `auth_login_limits` | Unique normalized login, Argon2id password hash, single constrained role, revocable refresh families and digest history, audit records and shared rate counters. |
| `classrooms`, `classroom_memberships`, `classroom_join_codes` | One responsible teacher, archival and enrolment history, and hashed, revocable join codes. Classroom events use the existing audit table. |
| `assignments`, `assignment_staff`, `assignment_versions` | Explicit staff relationship, unique version numbers and a validation/publish workflow. Freeze published test, runtime and reference configuration. Scope every lookup to the caller. |
| `test_cases`, `reference_solutions` | Foreign key to an assignment version, unique case order, visibility, language and resource policy. Access hidden data only through authorized authoring and grading paths. |
| `submissions`, `submission_jobs`, `submission_results` | Owner, assignment version, source, language and hash of the validated request. Use an owner-scoped unique idempotency key, a unique job and result per submission, and an index for eligible jobs. Retain verdict, public projection, score, timestamps and runtime/model provenance. |
| `audit_events` | Record administrative role and assignment publication changes with actor, action, target and time. Use redacted metadata and define retention and deletion rules before pilot. |

Phase 2.3F adds an application ingress ceiling of 128 KiB for the current JSON routes. Configure the proxy to match or reduce that ceiling and enforce header, read and concurrency limits. Liveness is independent of PostgreSQL. Readiness checks the expected migration head with column-level version access, writability, required grants and application signing configuration. Deploy migrations and runtime grants explicitly. [Remediation evidence](PHASE_2_3_REMEDIATION.md).

## 2. Authentication and scoped RBAC

Phase 2.2 implements administrator-provisioned accounts, email/password login, three constrained roles, temporary-password enforcement and database-backed session revocation. Use the [authentication contract](AUTHENTICATION.md) for routes, browser protections, privileges and operating limits. Phase 2.3 combines the current role with ownership and membership. Future assignments should reuse classroom access rules. [Classroom contract](CLASSROOMS.md).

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
