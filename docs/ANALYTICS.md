# Academic analytics and CSV reports

Analytics uses query-time PostgreSQL aggregates over assignment, submission, classroom, membership, concept and saved diagnostic records. It requires revision 0007 and the existing restricted runtime role. Grade, assignment and diagnostic write paths are used as before.

## Access and filters

Use the existing authenticated session and role requirements.

| Request | Scope |
| --- | --- |
| `GET /api/v1/analytics` as a student | Own submissions from classrooms where membership is current. Optional classroom and assignment narrow the scope. An assignment must have a published version. |
| Same as a teacher | An owned `classroom_id` is required. Optional `assignment_id` and `student_id` must belong to that classroom. Prior members' submissions remain available under staff oversight. |
| Same as an administrator | Institution-wide aggregates. The response contains counts and scores without student names or identifiers. Classroom, assignment and student filters are unavailable for this aggregate. |
| `GET /api/v1/analytics/reports/{report}` | The same scope and filters with a role-specific CSV projection. |

Optional `start` and `end` are inclusive UTC dates. The default is the latest 90 days through today. An explicit end with no start uses the 90 days through that end. The server rejects future end dates, reversed ranges and windows longer than 366 days. Activity is filtered by submission creation time. Optional `language` accepts `python` or `c`. Grade language comes from its immutable version. Published catalog and opportunity language come from the latest published version. Administrative lifecycle counts use the newest version, including drafts. Out-of-scope nested IDs return 404. An unsupported role/report combination returns 403, and malformed input returns 422.

Use `limit` 1–100 (default 20) and `offset` 0–10,000 (default zero) to page concept, classroom learner and assignment breakdowns. Summary cards use the entire authorized filter scope. Recent activity shows ten records and recommendations show eight. The teacher's filter pickers show the first 100 classroom, assignment or roster records. Classroom and assignment pages provide exact-scope links, including for records outside the pickers. Queries select bounded result sets and time out after three seconds per statement. A timeout produces a redacted 503.

## Definitions

| Metric | Numerator, denominator and assumptions |
| --- | --- |
| Completed attempts | Count of submissions in the window that have status `completed` and a deterministic score. Queued, running and infrastructure-failed records can appear in activity/status reports. They contribute zero observations to academic calculations. |
| Attempted and solved assignments | Distinct logical assignment IDs across versions. A learner attempted one if they have an included grade. A learner solved one if any included grade has verdict `passed`. Staff aggregate distinct assignments and also separate counts of learner-assignment pairs. |
| Average, first, latest | Group grades by learner and logical assignment. Take maximum score, first score, or latest score within the date and language selection, then average the selected values equally across those pairs. Attempt ordering is creation time then submission UUID. An empty average is null. |
| Participation and completion | For the visible published catalog, the denominator is current active roster × published assignments in each classroom, summed over the scope. The numerators are distinct current-roster opportunities with at least one included completed grade or passing verdict, respectively. Published work remains in this historical catalog after archive or deadline. Membership removal takes it out of student access. An empty denominator is displayed as unavailable. Date filters affect academic evidence, while the denominator uses the current catalog and active roster. |
| Assignment difficulty indicators | Show declared difficulty with observed average best score and solved share among participating learners. Small cohorts and lack of attempts limit interpretation. |
| Weekly trends | Group by week beginning Monday UTC, learner and logical assignment. Average one best score per pair in each week. A pair may contribute once in multiple weeks. Only weeks with grades appear. |
| Language and distributions | Language means give one best score per pair within that language, and include separate attempt and distinct assignment counts. Classroom distribution bins one best score per learner-assignment pair into 0–<20, 20–<40, 40–<60, 60–<80 and 80–100. |
| Concept evidence | Use tags from each exact graded version. A learner-assignment-tag combination contributes once at its best score on versions with that tag. Average these observations equally. Count distinct assignments for evidence sufficiency, learner-assignment observations separately, and use the latest associated submission time for recent activity. |
| Heuristic bands | Fewer than two distinct graded assignments means insufficient evidence. Otherwise below 60 is needs practice, 60 to below 80 is developing, and 80 and above is strong observed performance. A missing concept has no score or band. Multiple tags receive credit from the same assignment score, which cannot isolate a skill or establish mastery. |
| Errors | Count nonpassing deterministic verdicts per completed attempt. Separately count saved advisory ML categories and recorded fallback outcomes for wrong answers. The diagnostic counts can overlap the deterministic wrong-answer count. Pending diagnoses and internal confidence, reasons and references are excluded. |
| Institution summary | Current active users by role, current classroom/archive and assignment lifecycle counts, plus filtered submission statuses and weighted best-score summary. Institution participation reports distinct learners with a grade and current active enrolled learners as separate counts because historical grades may include former members. |

## Practice rules

A recommendation must use an accessible latest published version in an unarchived classroom and assignment, with a deadline still open according to PostgreSQL. Any earlier passing grade excludes that logical assignment even outside the current analytics window. Eligible work with a tag supported by at least two graded assignments below 60% ranks first. Within this relevance order, beginner work precedes other difficulty levels, then lower previously observed scores, then title and stable ID. Tags and previous scores use the requested evidence window. General recommendations are labelled as such and give beginners priority. A lack of eligible assignments shows an empty state.

## CSV downloads

| Role | Report keys |
| --- | --- |
| Student | `progress`, `history`, `concepts` |
| Teacher | `classroom`, `assignments`, `students`, `concepts` |
| Administrator | `overview` |

Filenames use the report key and end date. Records include the UTC date range, specific headings and timestamps for activity or evidence when applicable. Summary reports use section, metric and value columns. Download responses use `text/csv` and `Cache-Control: no-store`. The server returns 422 when a report would exceed 1,000 data rows. Narrow the filters to obtain a smaller export. Oversize reports are rejected before emitting CSV. Text beginning with formula prefixes, including after leading whitespace, or spreadsheet control characters is prefixed with an apostrophe. CSV escaping handles delimiting characters. Credentials, internal model metadata, hidden test data, learner source and reference solutions are outside the export fields.

## Local usage

Open **My progress**, **Classroom analytics** or **Academic overview** from the corresponding workspace navigation. Charts include an expandable text view of the plotted values. Reports use the active filters. See the local start and browser-test instructions in [FRONTEND.md](FRONTEND.md).
