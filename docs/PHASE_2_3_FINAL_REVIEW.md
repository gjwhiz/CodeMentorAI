# Phase 2.3R2 final operational review

**Date** 2026-12-12  
**Recommendation** **GO for supervised local Phase 2.4 development after review and approval.** Deployment remains gated on the unresolved dependency and operational risks below. Phase 2.4 was not started.

The three High findings from the [original audit](PHASE_2_3_REVIEW.md) have passed final operational verification. This review also checked the [Phase 2.3F remediation evidence](PHASE_2_3_REMEDIATION.md), relevant source changes and regression tests.

## Final status by finding

| ID | Severity | Status | Final evidence |
| --- | --- | --- | --- |
| H-01 | High | Resolved | The corrected 42-pin lock installed into a new Python 3.10.12 service venv. The recorded interpreter and pip paths pointed into that environment. pip 26.3, setuptools 84.1.0, lock comparison, `pip check` and 68 tests all passed. |
| H-02 | High | Resolved | The primary API returned 200 at revision 0004 under the dedicated runtime role. Automated disposable tests rejected an older revision, missing grants, missing signing configuration and read-only transactions. Restoring schema or write access restored readiness. |
| H-03 | High | Resolved | Real HTTP with declared and chunked bodies succeeded at 131071 and 131072 bytes and returned 413 at 131073 and 262144 bytes. Automated coverage also checks that reading stops after an oversized chunk. |
| M-01 | Medium | Resolved | Live invalid text, malformed JSON and an out-of-range offset returned 422. Tests cover the corresponding admin and roster input boundaries. |
| M-02 | Medium | Resolved | With connections disabled only for the disposable database, live liveness returned 200 and readiness and a protected application route returned redacted 503s. Both recovered to 200. Logs included request correlation and route. Tests distinguish connection failures from programming and integrity errors. |
| M-03 | Medium | Resolved | Startup requires a distinct runtime credential. Verified the primary runtime role can read only the Alembic revision column and can insert audit events. It lacks schema CREATE, classroom DELETE, audit SELECT and Alembic revision UPDATE. |
| M-04 | Medium | Resolved | Revision 0004 uses a database-coordinated order for classroom code issuance and removal. The live removed member received 404 for the earlier code and could rejoin under a newly issued code. Disposable regressions cover skewed timestamps and preserved removal history across the migration round trip. |
| M-05 | Medium | Deferred | Expired counters, token/session families and code digests have no retention job. Sustained use can grow these tables. Define retention and a dedicated cleanup role before unattended or pilot use. |
| M-06 | Medium | Resolved for the current lock scope | Bounded tests pause administrative Argon2 work while an unrelated classroom write completes, and verify that the administrative session is checked again before writing. Sustained multi-worker contention remains unmeasured. |
| M-07 | Medium | Partially resolved | The working tooling pins address the prior pip/setuptools metadata findings. The running backend still uses dnspython 2.8.0 under Python 3.10 and retains the two known advisories. The Python 3.12 candidate below uses a patched release. |
| L-01 | Low | Resolved | Clean install and the full suite passed. Regression assertions independently cover incompatible-schema readiness, expired unrevoked codes, exact membership uniqueness, request limits, invalid inputs and database failures. |
| L-02 | Low | Deferred | Shared rate-limit and audit logic remains coupled to identity and classrooms. Factor this into neutral modules before a third domain needs both, with transaction and authorization regression coverage. |

## Primary database and recovery evidence

- Inspected `codementorai` on PostgreSQL **17.12** at `127.0.0.1:55432`. It was at **0003**, and all eight application data tables were empty. The previous FastAPI process was stopped, and no other primary database sessions were present before migration.
- Before applying changes, created the PostgreSQL custom-format dump `backend/tmp/backups/primary-pre-0004-20261212T090553Z.dump` with mode `0600`. Size **24,205 bytes**, SHA-256 `2e346a00f9bae9d6f5bfd19d5fcd8159da6798ce74595adf44f9cda6be1ce69c`. It is Git-ignored and should remain private.
- Read the archive contents with `pg_restore --list` and successfully restored the archive into an isolated database before changing the primary. The restored revision, table counts, row digests and code revocation state matched the primary baseline. The restore drill used the existing PostgreSQL roles. The archive is a database-level backup. Cluster roles are managed separately. [PostgreSQL pg_dump documentation](https://www.postgresql.org/docs/17/app-pgdump.html).
- Applied Alembic **0004**, refreshed runtime grants with `configure-local-runtime`, and verified **0004 (head)** and **no new upgrade operations detected**. Pre-existing column data matched across all eight tables, and no old codes required revocation. The primary's empty history limits the before/after comparison. Populated classroom membership and join-code preservation behavior was independently exercised on disposable PostgreSQL.
- Started only FastAPI, using `backend/tmp/r2-venv/bin/python` on `127.0.0.1:8000`. The primary PostgreSQL service and Piston were preserved.

## Live API and regression evidence

| Scope | Actual result |
| --- | --- |
| Primary service | Swagger `/docs`, `/openapi.json`, `/api/v1/health` and `/api/v1/ready` all returned **200**. Health returned `{"status":"ok"}` and readiness returned `{"status":"ready"}`. |
| Login, identity and administration | The disposable TCP run verified initial administrator setup, temporary-password gates, password change, administrator user creation/read/update, teacher and student login, refresh rotation and replay rejection, and immediate revocation after account deactivation. |
| Classrooms | Verified teacher creation, cross-owner denial, nonmember denial, roster permissions, student join, removal and pre-removal code rejection, re-enrolment via a fresh code, and archive behavior. Parallel manual enrolment produced one **201** and one **409**, with one membership. |
| HTTP and failure handling | The isolated run recorded **74 asserted status/request-ID pairs plus one expected duplicate-enrolment 409**. Invalid inputs, request-size boundaries and redacted outage/recovery responses behaved as stated above. All restore and demonstration databases and roles were cleaned up. No demonstration rows were written to the primary. |
| Backend automated suite | **68/68 passed** on PostgreSQL from the newly installed service environment. `pip check` passed. The two existing FastAPI/OpenTelemetry and Starlette/HTTPX deprecation warnings remain. |
| Phase 0 | Inference **15/15**, hints **36/36**, integrated grading **18/18**, and frozen checksums **13/13** passed. The full `engine/` and `ml/` fingerprint matched across **13,342 entries**. |
| Local deployment | Piston remained at `127.0.0.1:2000` on container `b877dfc9dd97` with the same start time and zero restarts. PostgreSQL remained on `127.0.0.1:55432`. |

I reviewed the tracked diff and untracked reviewable files. The changed paths matched the existing classroom/remediation scope plus this review and project status. The scan found no actual local credential values or generated artifacts in that surface. The private environment, service venv, logs and backup are ignored. The historical audit hash matched its original value. No commit or push was made.

## Backend-only Python 3.12 assessment

**Side-by-side feasibility.** Ubuntu 22.04.5 under WSL currently uses `/usr/bin/python3` 3.10.12 and glibc 2.35. No `python3.12` executable or package candidate was present in the configured APT inventory. A versioned CPython 3.12 executable can be installed into a dedicated user-owned prefix using CPython's documented `make altinstall` method. Use the explicit versioned binary when creating the backend venv. [CPython on Unix](https://docs.python.org/3/using/unix.html).

**Dependency compatibility.** With the existing versions plus dnspython **2.9.2**, I checked PyPI exact-version `Requires-Python`, available non-yanked CPython 3.12/ABI3 or universal Linux x86_64 wheel tags against glibc 2.35, and the marker-active runtime, development and build dependency requirements. All **42 candidate pins** passed the version and wheel checks, and the active graph had no unmet requirement. `exceptiongroup` and `tomli` were outside that graph on 3.12. This is package metadata evidence. Runtime imports and tests on 3.12 were not executed. [PyPI JSON API](https://docs.pypi.org/api/json/).

**Advisories.** Upstream lists 2.9.0 and 2.9.2 as the patched thresholds for the two reported dnspython advisories. Candidate 2.9.2 covers both, declares Python ≥3.11 and had no non-withdrawn advisories in the checked release metadata. The production dependency risk remains open until the patched environment is installed and tested. The current email validation disables DNS deliverability checks. This review did not test advisory reachability. [dnspython 2.9.2](https://pypi.org/project/dnspython/2.9.2/), [first advisory](https://github.com/advisories/GHSA-45c3-73f7-pv4m), [second advisory](https://github.com/advisories/GHSA-vvf4-9x63-8xvv).

**Safest migration.** After approval, verify a supported CPython 3.12 patch release and install it in a dedicated prefix. Re-resolve a 3.12 backend lock with dnspython 2.9.2 or a verified later patch. Run `pip check`, the complete backend suite and live disposable PostgreSQL workflows on both environments before switching the service interpreter. Keep the proven 3.10 backend venv available for rollback. Leave the frozen model on its pinned Python 3.10 ML venv. For future inference, keep the worker or adapter in a separate process so the API interpreter and joblib/scikit-learn runtime can vary independently. Piston's runtimes are controlled by its existing container. [Model persistence compatibility](https://scikit-learn.org/stable/model_persistence.html). No Python upgrade was performed in this review.

## Remaining gates

For production, resolve M-07 through a verified backend migration and finish the deployment ingress and runner-isolation review. M-05 retention is required before unattended or pilot use. L-02 remains scheduled before broader domain reuse. No sustained multi-worker load, external proxy behavior, or runner egress guarantees were established here. Phase 2.4 remains pending approval.
