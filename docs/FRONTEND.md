# Academic workspace frontend

The React/TypeScript workspace uses Vite, Tailwind CSS, React Router, TanStack Query, Lucide icons, and Monaco bundled locally with Python and C language definitions. Shared tokens, form controls, navigation, status badges and panels support light and dark themes. Student routes use live APIs. Teacher and administrator workspaces use the same session, theme and protected shell.

## Run locally

Use Linux Node.js 24 and npm 11 in WSL. Keep PostgreSQL and Piston private and running, and use the locked backend interpreter in the existing virtual environment. From the repository root, in three terminals:

```sh
# API
cd backend
AUTH_ORIGIN=http://127.0.0.1:5173 AUTH_COOKIE_SECURE=false ML_ASSISTANCE_ENABLED=false \
  tmp/phase5-venv/bin/python -B -m uvicorn codementorai.main:create_app --factory \
  --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

```sh
# Worker
cd backend
ML_ASSISTANCE_ENABLED=false tmp/phase5-venv/bin/python -u -B -m codementorai.submissions.worker
```

```sh
# Frontend
cd frontend
npm ci
npm run dev
```

Open [the academic workspace](http://127.0.0.1:5173/). Use that exact origin. Vite forwards `/api/v1` to loopback FastAPI and preserves the browser Origin and CSRF header. Keep all three services on loopback. Use a single browser origin per local API/cookie setup. A supported browser with Web Locks is required for safe cross-tab refresh. A changed frontend port requires the corresponding `AUTH_ORIGIN`; `FRONTEND_PORT` and `BACKEND_PORT` configure the Vite proxy. [Vite requirements](https://vite.dev/guide/), [Web Locks API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Locks_API).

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

Provision the initial administrator with the existing backend CLI, then sign in through the browser. Use **Accounts → New account** to provision a teacher and student and deliver temporary credentials privately. Both change their password on first login. An administrator can copy the account UUID from the detail page for manual enrolment or classroom creation on behalf of a teacher. Teachers can search within a classroom roster.

The teacher creates a classroom and generates a join code under **Access**. Share the code privately. Generation replaces the previous code. Leaving the tab discards the displayed value. Under **Assignments**, create a draft, add public and hidden tests, add a reference in Monaco, then validate and publish from **Publication**. **Versions** opens exact historical snapshots. Fork a published snapshot to prepare changes privately. The student joins and submits through the existing workspace. Teachers can review results by classroom or assignment. Administrators have read-only assignment oversight. Historical submitted source is outside the API contract.

Staff dashboards show up to six classrooms, twenty latest assignment versions and one hundred roster members per classroom. Administrator role and status summaries cover the first hundred accounts. Use paginated listings for larger sets. Staff results identify students and version snapshots by UUID. Use **Refresh results** for a pending grade or diagnosis. Keep passwords, join codes and private fixtures out of screenshots and logs.

For an approved demonstration only, set `ML_ASSISTANCE_ENABLED=true` in both API and worker commands, restart those processes, and have the owning teacher opt in through classroom **Access → Enable classroom assistance**. Use only eligible Python wrong answers. Return both processes to the default false afterwards. With the gate disabled the student still receives generic or deterministic guidance. Use [diagnostics policy](DIAGNOSTICS.md) for details.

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
PLAYWRIGHT_BROWSERS_PATH="$PWD/tmp/browsers" CODEMENTOR_TEST_PYTHON=3.12 npm run test:e2e
```

Playwright starts a disposable API at 8001 and a frontend at 5174, with the existing PostgreSQL and Piston services. Linux Chromium needs its normal system libraries. The verification WSL lacked NSS, NSPR and ALSA, so the Jammy packages were extracted into `tmp/browser-libs/root` without changing the operating system and the tests ran with `LD_LIBRARY_PATH="$PWD/tmp/browser-libs/root/usr/lib/x86_64-linux-gnu"`. Screenshots are generated under `frontend/tmp/e2e/`. The default test worker uses Chrome headless on loopback. See the [student review](PHASE_3A_REVIEW.md) and [management review](PHASE_3B_REVIEW.md) for coverage and limits.


For the Firefox compatibility smoke (run with `CODEMENTOR_TEST_ML=false`), install Firefox in the same Playwright browser directory and set `CODEMENTOR_TEST_BROWSER=firefox`. Use the locked backend interpreter by setting `CODEMENTOR_TEST_PYTHON=3.12`. The default browser remains Chromium.

The submission detail page offers an on-demand, read-only source viewer under the existing access rules. Progress refreshes when opened after grading. The chart and analytics routes load separately from the initial shell.
