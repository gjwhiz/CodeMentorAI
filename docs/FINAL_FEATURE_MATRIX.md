# Final academic feature matrix

| Scope | Status | Evidence or limit |
| --- | --- | --- |
| R1 · Published assignments and Python/C submissions | Verified | Version-bound idempotent submission, classroom authorization, asynchronous status and public projection in PostgreSQL and browser workflows. |
| R2 · Deterministic grading | Verified | Real Python/C execution, immutable cases, score/verdict distinction, bounded concurrency, infrastructure retry and fencing. |
| R3 · Progressive hints | Partial against the original wording | Three levels are available. Approved implementation exposes bounded public input and expected output at level 3. Learner stdout, stderr and hidden evidence stay private. |
| R4 · Optional Python ML | Verified for supervised use | Frozen model subprocess, explicit operator/classroom opt-in, advisory output, general fallback, and C deterministic behavior. |
| R5 · Provisioning and role boundaries | Verified | Forced password change, scoped CRUD, refresh rotation, report and source access. Staff MFA and outbound email are deferred. |
| R6 · Runner controls | Partial | Loopback and bounded local execution verified. Privileged container and colocated host prevent production qualification. |
| R7 · Frozen artifacts and benchmark | Verified | Thirteen SHA-256 checks and existing inference/hints/core checks. Historical synthetic benchmark does not establish live learner accuracy. |
| Classroom and assignment management | Verified | Roster lifecycle, join-code ordering, version authoring, reference validation, archive and student publication visibility. |
| Student progress and reports | Verified | Weighted assignment metrics, concept evidence, eligible recommendations, student/teacher/admin analytics and scoped CSV. PDF is deferred. |
| Historical submitted source | Verified | API and opt-in text viewer under existing access restrictions. |
| Standalone public-only practice | Deferred | Durable queue currently binds execution jobs to graded submissions. A safe new job type needs admission, lifecycle and analytics separation. |
| Operational retention | Verified on disposable data | Bounded dry-run and transactional CLI. Pilot scheduling and educational retention policy remain gated. |
| Production release and sustained load | Deferred | See deployment gates, isolated runner requirements and limited browser/load evidence. |

[Requirements](REQUIREMENTS.md) · [Architecture](ARCHITECTURE.md) · [Analytics definitions](ANALYTICS.md) · [Security and limitations](SECURITY_AND_LIMITATIONS.md)
