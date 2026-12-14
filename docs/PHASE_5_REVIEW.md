# Phase 5 final system review

**GO for supervised local final demonstration preparation after approval. NO-GO for production deployment.**

Phase 4 is approved and recorded in local commit `9e41ea8`. Phase 5 adds bounded operational retention, scoped historical source, a patched backend environment, and targeted reliability and frontend refinements. [Final requirements coverage](FINAL_FEATURE_MATRIX.md) · [Security and retention policy](SECURITY_AND_LIMITATIONS.md)

## Runtime and dependency remediation

The API and worker were switched to a clean, isolated Python 3.12.16 environment after the full PostgreSQL suite and disposable browser workflows passed. The 40-pin backend lock includes dnspython 2.9.2, which is above or at the patch levels for the two reported advisories. A scan of exact PyPI release metadata found zero non-withdrawn entries for those 40 pins. Installation, pip check, runtime imports, real Piston grading, and the frozen-model subprocess all passed on the candidate environment. The prior 3.10 environment and lock remain available for rollback. The system and frozen-model interpreters were preserved. [CPython 3.12.16](https://www.python.org/downloads/release/python-31216/) · [dnspython advisory 1](https://github.com/rthalley/dnspython/security/advisories/GHSA-45c3-73f7-pv4m) · [dnspython advisory 2](https://github.com/rthalley/dnspython/security/advisories/GHSA-vvf4-9x63-8xvv)

## Reliability and security

- Real bounded workload processed four simultaneous-admission Python/C submissions using two worker threads in 0.50 seconds from admission through saved grades. All four scored 100%. The workload used disposable accounts and is local evidence only. PostgreSQL tests passed worker interruption, expired claim recovery, stale claim rejection, duplicate admission, simulated runner transport failure and diagnostic failure. A real HTTP test made a disposable PostgreSQL database temporarily unavailable and observed liveness 200, readiness 503 and readiness recovery to 200. The previously intermittent classroom test passed five isolated repetitions.
- Runner probes observed separate working directories, no successful outbound connection to a documentation address, an enforced sleep timeout and successful follow-up, and rejection of a small allocation above the configured limit. HTTP preflight lacked a CORS allow header. The original loopback Piston container stayed up. Privileged shared-host runner placement, network policy and sustained load remain production blockers. The adapter's transport-outage path was exercised with test doubles.
- Maintenance uses a distinct identity and bounded dry-run or apply batches. It preserves token families within their replay window and retains source, grades, test evidence and assignment versions. PostgreSQL tests verified limited grants and preserved academic records. Primary cleanup was not run.
- Submitted source uses the existing submission scope and no-store projection and displays escaped text on demand. Disposable tests cover owner, staff, unrelated roles, removed membership and anonymous access. Existing PostgreSQL/browser regression coverage verifies session invalidation, refresh rotation, temporary passwords, CSRF, hidden and reference data privacy, body limits, rate limits and CSV formula safety.

## Application refinements

Chromium exposed stale progress immediately after a corrected submission. Progress now refreshes on entry and the workflow confirms the updated average, solved count and concept score. Analytics is loaded by route, reducing the initial production JavaScript from approximately 390.4 kB to 379.8 kB minified. The lazy editor remains approximately 2.8 MB minified and Vite reports its size. Browser memory and sustained production polling behavior were not benchmarked.

Firefox passed authentication, HttpOnly cookie and session restoration, regular keyboard Monaco editing with correct submitted payload, real Python wrong-answer grading with operator ML disabled, analytics and CSV, and narrow navigation. Earlier Firefox attempts exposed differences in Playwright synthetic multiline input. Chromium separately verifies the complete multiline Python/C, advisory hint and corrected-resubmission workflow. WebKit downloaded but could not launch with the installed GTK4/GStreamer libraries.

## Final checks and state

| Item | Evidence |
| --- | --- |
| PostgreSQL backend | 120/120, including live runner/model and disposable database outage recovery. Two existing dependency deprecation warnings. |
| Frontend | Vitest 13/13, TypeScript, ESLint and production build passed. npm audit reported zero vulnerabilities. |
| Chromium | 3/3 complete workflows with real Python/C grading, progressive hints, corrected re-submission, updated progress, source and CSV. |
| Firefox | 1/1 focused Firefox 162.0 workflow, operator ML disabled. |
| Phase 0 | Inference 15/15, hints 36/36, integrated grading 18/18, frozen SHA-256 13/13. |
| Primary | PostgreSQL 17.12 at Alembic 0007, no drift. API and Vite readiness verified, grading worker running on Python 3.12.16 with ML disabled, Piston Python 3.12.0 and C 10.2.0 available. |
| Git | HEAD 9e41ea8 on main. Phase 5 uncommitted with an empty index. Two historical document edits remain separate. |

Browser workflows create disposable accounts, classrooms and assignments. Standalone public-only execution remains deferred. Pilot and production still require approved educational retention and maintenance scheduling, dedicated runner isolation, sustained concurrency/failure qualification, deployment identity and network controls, and browser accessibility expansion.
