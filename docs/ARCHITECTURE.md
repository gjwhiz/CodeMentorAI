# Proposed application architecture

Phase 2.1 implemented the local backend and database foundation. Phase 2.2 provides authentication and role-based access. Phase 2.3 implements classroom ownership, enrolment and classroom-scoped authorization. The remaining application components are proposed. Existing `engine/` and `ml/` remain the Phase 0 baseline.

## System boundaries

Use a Python modular monolith with a **FastAPI web process**, a **separate worker process**, **PostgreSQL**, and **private Piston**. The two Python processes share domain types and services from one backend package. Serve a **React and TypeScript** browser application, built with Vite, on the same origin as the API for the initial pilot.

```mermaid
flowchart LR
    UI[Browser application] --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    Worker[Grading worker] --> DB
    Worker --> Piston[Private Piston runner]
    Worker --> ML[Frozen Python diagnosis adapter]
```

- The API owns HTTP validation, session handling, resource authorization, assignment changes, submission acceptance and result projection.
- PostgreSQL holds versioned assignments, users, sessions, submissions and durable jobs. A submission and its job are created in one transaction.
- The worker owns Piston timeouts and retries, deterministic assessment, diagnostic and hint adapters, and result persistence. Run frozen ML in a worker-side isolated process or equivalent import boundary because the Phase 0 loader has process-global effects.
- The browser consumes the versioned API contract. It renders pending and terminal states, authorized public evidence and progressive hints. It receives neither runner access nor grading fixtures.
- Piston receives only the source, stdin, language and execution limits needed for the job. Plan a separate restricted execution host or VM, with private access from workers. The present privileged local container serves the feasibility environment.

## Proposed repository layout

```text
backend/
  pyproject.toml
  alembic.ini
  migrations/
    versions/
  src/codementorai/
    main.py
    api/v1/
    auth/
    classrooms/
    assignments/
    submissions/
    grading/
    integrations/
      piston/
      diagnostics/
    db/
    worker/
  tests/
    unit/
    integration/
    contract/
frontend/
  package.json
  src/
    app/
    components/
    features/
      auth/
      assignments/
      submissions/
      hints/
    lib/api/
  tests/
docs/
engine/
ml/
```

Keep versioned API transport and response types in `api/v1/`. Keep domain rules close to their modules and keep database setup in `db/`. PostgreSQL is the initial queue to keep accepted submissions and jobs atomic. Reassess it if measured throughput or fairness calls for a dedicated broker.

## Decisions to review

| Topic | Working proposal and concern |
| --- | --- |
| Identity | Administrator-provisioned email/password accounts, Argon2id, memory-only JWT access tokens and rotating HttpOnly refresh cookies. Staff MFA and email delivery are deferred. [Authentication contract](AUTHENTICATION.md). |
| Authorization | Admin, teacher and student roles. Resolve current role and session in PostgreSQL. Classroom routes enforce teacher ownership and active student membership. Assignment scope and publication rules are future work. [Classroom contract](CLASSROOMS.md). |
| Python compatibility | The Phase 0 parser is 3.10, and Piston runs Python 3.12. Test 3.12 syntax and use fallback when the frozen diagnostic adapter cannot parse a submission. Pin a supported product interpreter separately. |
| Verdict and privacy | Preserve fixture compatibility while defining whitespace, limits and error precedence. Store enough evidence for audit and hint reuse, with a retention policy. Keep hidden case details internal. |
| Model and isolation | Support configurable advisory diagnostics for controlled academic demonstrations and keep them disabled by default for unrestricted production. Set independent quality and production runner isolation gates before opting in or enabling learner traffic. See [requirements](REQUIREMENTS.md) and [backend plan](BACKEND_PLAN.md). |
