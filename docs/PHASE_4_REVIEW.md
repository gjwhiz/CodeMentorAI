# Phase 4 integrated review

**Recommendation: GO for supervised local final system testing after approval.**

Phase 4 adds student progress, concept evidence and practice recommendations, classroom analytics, institution-wide academic summaries and scoped CSV downloads. PostgreSQL derives the metrics from existing records. [Metric definitions and API contracts](ANALYTICS.md)

## Coverage and evidence

| Requirement | Status | Evidence |
| --- | --- | --- |
| Phase 3B checkpoint | Verified | HEAD is f77c3b3 with the requested message. Neither historical line-ending edit is in the commit. |
| Student progress, attempts, versions, trends and languages | Verified | Independently scored PostgreSQL fixtures and Chromium with real Python/C grades. One passing assignment and two wrong answers gave 33.3% average best score. |
| Concept bands and practice ordering | Verified | PostgreSQL fixtures cover two-assignment evidence, insufficient evidence, exact-version tag de-duplication, prior passing grades, deadlines and archive. Chromium displayed relevant iteration practice. |
| Teacher participation, student and assignment summaries, trends, scores and error series | Verified | PostgreSQL checks ownership, filtering, distributions and score arithmetic. Chromium confirmed 66.7% average, 75% participation and 50% completion for two learners and two published assignments, then 100% average under the C filter. |
| Administrator institution summaries | Verified | PostgreSQL status/lifecycle counts and privacy checks. Chromium confirmed two completed grades and the matching administrator CSV without student names. |
| Student, teacher and administrator reports | Verified | PostgreSQL checks authorization, formula protection, export limits and exact history values. Chromium downloaded student history, teacher student performance and an administrator overview. |
| Compatibility and service health | Verified | Primary database remains at 0007, Alembic reported no schema drift, loopback API and proxied readiness responded, the worker was running and the existing Piston container remained available. |
| PDF, model additions and Phase 5 | Deferred | CSV meets the approved reporting scope. Final system testing awaits approval. |

The tests treat queued and failed infrastructure jobs separately and verify current membership, nested classroom/assignment scope, invalid dates and privacy. PostgreSQL tests use disposable databases. Browser testing used a separate disposable database, API and worker. Screenshots are in the ignored frontend/tmp/e2e directory. Phase 4 captures student-progress.png and teacher-analytics.png.

## Defects corrected during verification

Analytics dropdowns now have explicit names matching their labels. Chromium assertions target the teacher metric card and student table row, resolving ambiguous text lookups while retaining exact score and identity checks. Practice excludes any previously passed logical assignment even when the passing grade is outside the selected period. Analytics statements use a three-second local database budget and return a redacted timeout response. Teacher classroom and assignment pages offer exact-scope links. The charts expose an expandable text view of the plotted values.

## Regression results

| Check | Result |
| --- | --- |
| PostgreSQL backend | 115/115 passed, with two existing upstream deprecation warnings |
| Vitest | 13/13 passed |
| Chromium | 3/3 passed with real Piston Python and C execution |
| TypeScript, ESLint, production build | Passed. Vite still warns about the lazy Monaco chunk. |
| npm dependency audit | Zero reported vulnerabilities with locked Recharts 3.11.3 |
| Phase 0 inference, hints and integrated grading | 15/15, 36/36 and 18/18 |
| Frozen SHA-256 | 13/13 |

## Limits

Analytics reflects the current roster and published catalog, with age and language filtering on grading evidence as documented. Concept bands are observations of assignment performance. Tags shared by several concepts cannot isolate individual skills. Report rows and date windows are capped. Teacher dropdowns list the first 100 choices. Larger datasets and cross-browser accessibility still need qualification. Existing retention, advisory remediation, runner isolation, shared-module work and sustained multi-worker verification remain deployment gates. Historical line-ending edits remain separate. The index is empty.
