# Student frontend

The React/TypeScript workspace uses Vite, Tailwind CSS, React Router, TanStack Query, Lucide icons, and Monaco bundled locally with Python and C language definitions. Shared tokens, form controls, navigation, status badges and panels support light and dark themes. Student routes use live APIs. Teacher and administrator shells provide account settings and indicate the remaining management work.

## Run locally

Use Linux Node.js 24 and npm 11 in WSL. Keep PostgreSQL and Piston private and running, and use the locked backend interpreter in the existing virtual environment. From the repository root, in three terminals:

```sh
# API
cd backend
AUTH_ORIGIN=http://127.0.0.1:5173 AUTH_COOKIE_SECURE=false ML_ASSISTANCE_ENABLED=false \
  tmp/r2-venv/bin/python -B -m uvicorn codementorai.main:create_app --factory \
  --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

```sh
# Worker
cd backend
ML_ASSISTANCE_ENABLED=false tmp/r2-venv/bin/python -u -B -m codementorai.submissions.worker
```

```sh
# Frontend
cd frontend
npm ci
npm run dev
```

Open [the student workspace](http://127.0.0.1:5173/). Use that exact origin. Vite forwards `/api/v1` to loopback FastAPI and preserves the browser Origin and CSRF header. Keep all three services on loopback. Use a single browser origin per local API/cookie setup. A supported browser with Web Locks is required for safe cross-tab refresh. A changed frontend port requires the corresponding `AUTH_ORIGIN`; `FRONTEND_PORT` and `BACKEND_PORT` configure the Vite proxy. [Vite requirements](https://vite.dev/guide/), [Web Locks API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Locks_API).

For the workspace-local tools installed during Phase 3A, substitute:

```sh
cd frontend
export PATH="$PWD/tmp/toolchain/node/bin:$PATH"
node tmp/toolchain/npm/bin/npm-cli.js ci
node node_modules/vite/bin/vite.js
```

The maintained portable dependency source is package.json and package-lock.json. Toolchain, build and tests' browser binaries and screenshots are ignored.

## Authentication and data

Access tokens are held only in JavaScript memory. Login, logout, password change and refresh coordinate via same-origin Web Locks. Refresh is single-flight per tab. A nonsecret local marker blocks an unsafe automatic refresh replay after an interrupted response, and the user can explicitly sign in again. Other tabs receive a nonsecret session-change signal and clear account state and queries. The browser stores no tokens, credentials, join codes, source, or results in persistent frontend storage. Theme preference and coordination markers are the only local storage values. Route guards complement API authorization.

The dashboard displays a bounded view derived from visible classrooms, published assignments and the latest five submissions. History uses API pagination and associates entries with their assignment and version, falling back to an ID when classroom metadata is outside the bounded lookup. Historical submitted source has no public response field. Draft code is in memory and is discarded on leaving the workspace. No client-side execution is performed. Use **Submit code** for grading. Standalone practice execution and analytics beyond existing records are deferred.

Submit sends a per-attempt idempotency key and the expected published version. The API checks that version while holding the admission lock. A new publication returns 409 without allocating a job, and a matching accepted retry returns the same ID. The frontend uses the HTTP 202 and same-origin status URL to follow the accepted job. Polling is scoped to the mounted view and pauses in background tabs. Terminal grades stop grade polling. The UI renders public test cases and safe hints from the backend, with no hidden evidence or probability display.

## Local demonstration

Use the existing backend administrator provisioning command and [administrator API](AUTHENTICATION.md) to create demo teacher and student accounts. Give the student their privately generated temporary password. With the teacher account, use the existing [classroom](CLASSROOMS.md) and [assignment](ASSIGNMENTS.md) APIs in local Swagger to create a classroom, issue a join code, add public and hidden cases and a reference, validate the reference, and publish. The student signs in through the frontend, changes the temporary password, and uses the join code. Keep demo data isolated. The browser harness automates the procedure with a disposable database, generated credentials, and a separate worker. It cleans up after itself.

For an approved demonstration only, set `ML_ASSISTANCE_ENABLED=true` in both API and worker commands, restart those processes, and have the owning teacher opt in through `PUT /api/v1/classrooms/{id}/ml-assistance`. Use only eligible Python wrong answers. Return both processes to the default false afterwards. With the gate disabled the student still receives generic or deterministic guidance. Use [diagnostics policy](DIAGNOSTICS.md) for details.

## Verification commands

```sh
cd frontend
npm ci
npm audit
npm run typecheck
npm run lint
npm test
npm run build
PLAYWRIGHT_BROWSERS_PATH="$PWD/tmp/browsers" npx playwright install chromium
PLAYWRIGHT_BROWSERS_PATH="$PWD/tmp/browsers" npm run test:e2e
```

Playwright starts a disposable API at 8001 and a frontend at 5174, with the existing PostgreSQL and Piston services. Linux Chromium needs its normal system libraries. The verification WSL lacked NSS, NSPR and ALSA, so the Jammy packages were extracted into `tmp/browser-libs/root` without changing the operating system and the tests ran with `LD_LIBRARY_PATH="$PWD/tmp/browser-libs/root/usr/lib/x86_64-linux-gnu"`. Screenshots are generated under `frontend/tmp/e2e/`. The default test worker uses Chrome headless on loopback. See [integrated review](PHASE_3A_REVIEW.md) for coverage and limits.
