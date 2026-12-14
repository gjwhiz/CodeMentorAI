# Phase 3A integrated review

**2026-12-14 · Ready for supervised local review.** The frontend is functional and uses the real FastAPI, PostgreSQL grading worker and private Piston stack. Teacher and administrator management features remain deferred.

## Checkpoint and scope

Phase 2.6 was already committed at `94affa5` with the requested message. The two existing independent-review documentation edits differ only in line endings and were preserved. Phase 3A is unstaged. No migrations, dependency changes in the backend, frozen model changes, primary demo data, or pushes.

The frontend provides memory-only authentication, required password change, role routing, responsive workspace and account shell, dashboard, classroom enrolment, assignment browsing and filtering, Monaco editing, submission polling and history, and AI Mentor progression. API paths and required fields were cross-checked against live OpenAPI. Historical submitted source is outside the frontend contract.

## Integrated findings and fixes

| Finding | Resolution and evidence |
| --- | --- |
| Assignment publication could race the open editor | Added the optional `expected_version_id` admission field under the existing classroom lock. Stale submissions now return 409 without a job. Correctly versioned retries replay the original result. Existing clients can omit the field. PostgreSQL regression checks both the stale admission and replay. |
| Concurrent cookie rotation or interrupted refresh | Use a shared Web Lock, per-tab single flight, and a nonsecret interrupted-refresh guard. Explicit login recovers when a refresh is uncertain. Browser evidence includes concurrent restoration in two tabs; tests also cover bounded 401 recovery, cache clearing, and no persistent token. |
| Mobile overlay lacked an unambiguous close control | Added a visible close button in the sidebar and Escape handling. Browser verified the menu and a 390-pixel history viewport without horizontal overflow. |
| Monaco transitive sanitizer advisory | Overrode Monaco's DOMPurify pin with patched 3.5.0. Clean npm lock install and audit returned zero advisories. Bundle imports the editor plus Python and C definitions rather than broad language registrations. |
| Browser fixture cleanup after SIGTERM | Uvicorn's signal re-raise interrupted teardown in earlier passes. Corrected the signal handling, removed the five inactive databases/roles created by those runs, and reran browser verification. Primary data was untouched. |

## Actual verification

| Check | Result |
| --- | --- |
| Package installation | Clean npm lock install passed under Node 24.18.0 and npm 11.16.0. npm audit reported zero known vulnerabilities in the installed tree. npm reports the pinned ESLint 9 line as deprecated. |
| Frontend checks | TypeScript and ESLint passed. Vitest **9/9**. Production build passed with the expected lazy Monaco chunk warning (about 2.8 MB minified, 720 KB compressed). |
| Real Chromium | Playwright **2/2**. Disposable backend and worker, actual Piston Python/C, forced password change, invalid/valid enrolment, assignment and Monaco edits, lost-response replay with one submission, Python advisory hints 1–3, C 100% result, Python generic guidance in an ML-opted-out classroom, simultaneous browser restoration, logout, mobile navigation and theme toggle. Teacher role was denied student routes. |
| Backend | **112/112** on PostgreSQL after the compatibility fix. Two upstream deprecation warnings. Primary Alembic **0007 (head)**, no drift, API and worker operational, frontend proxy ready at 5173. |
| Phase 0 | **15/15** inference, **36/36** hints, **18/18** integrated grading, **13/13** frozen hashes. No protected-tree, Piston or backend dependency lock changes. |

Browser coverage is Chromium plus mobile viewport emulation. Firefox, Safari, physical mobile, screen readers and extended outage/load behavior have not been exercised. The disabled ML browser scenario uses the authorized classroom opt-out while the disposable operator flag is enabled. The running primary API and worker retain their operator defaults of ML off. Grade/hint polling is bounded and foreground-only; prolonged worker retry and terminal outage behavior are covered in the existing backend tests.

Screenshots are generated locally under `frontend/tmp/e2e/`: `classroom.png`, `workspace.png`, and `mobile-history.png`. The loose local toolchain and browser evidence are ignored. See [frontend guide](FRONTEND.md) and [development checkpoint](DEVELOPMENT_CHECKPOINT.md) for exact start/test commands.

## Remaining limitations

Standalone practice execution, historical source display, analytics beyond available records, and full teacher/administrator interfaces are deferred. The editor bundle is lazy but large. Existing deployment gates remain open for runner isolation, retention, dependency remediation, shared-module debt, sustained multi-worker verification and the intermittent classroom regression.
