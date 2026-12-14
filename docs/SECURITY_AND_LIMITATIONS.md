# Security, retention and deployment limits

## Supervised local boundary

The workspace serves Vite and FastAPI on loopback. PostgreSQL and Piston remain privately published on 127.0.0.1 ports 55432 and 2000. Keep the runner outside the browser API surface. The local runner uses a privileged bridge-network container. An Origin preflight from the Vite origin received no CORS allow header, the frontend proxy only forwards the backend API, and the execution adapter uses loopback server-side. Local clients on the workstation can still reach the published Piston port. The container privilege and shared host remain production blockers.

Harmless probes wrote a unique file and found it absent in the next job, observed network-unreachable from a sandbox TCP connection to a documentation address, and observed an 800 ms execution limit returning a timeout before a normal follow-up succeeded. At a 48 MiB run limit, a bounded 60 MiB allocation was terminated with status RE and exit 137. This verifies bounded behavior for those cases. Keep a production gate for independent worker placement, removal of privileged host access, deny-by-default egress and firewall rules, private authenticated transport, pinned images, audited sandbox/cgroup enforcement, lifecycle and host isolation, and multi-worker capacity qualification. Use an isolated replacement installation for production and test its controls before routing any learner traffic.

## Authentication and academic data

Use server-side session, temporary-password and role checks. Browser access tokens stay in memory. Credential endpoints enforce Origin and CSRF headers. Refresh serializes across tabs and rotates HttpOnly cookies. Source viewing is opt-in from submission detail. Students see their own source through current classroom membership. Owning teachers and administrators retain existing academic oversight. Authorisation is evaluated on every source request. The page renders source as text; tests and reference-source fields are absent from this payload. Existing request-body limits, bound query parameters, safe logging, deterministic grading, restricted database credentials and CSV protection are unchanged.

L-02 is deferred. The common audit and rate-limit helpers still live under auth, while classroom locking and ownership live under classrooms. Existing callers deliberately share these transaction boundaries. No cycle or correctness defect required moving the primitives in this milestone. Revisit when extracting deployable modules or expanding the shared abstraction.

## Operational retention

Use an explicit local maintenance identity separate from the runtime and migration identities. The setup command grants the new identity access only to the operational tables and columns used by retention. It cannot read student source or delete academic records. Keep its credentials in the private environment and out of API and worker launch environments if using separate secret files or service management. Provision once with the trusted migration configuration.

```sh
cd backend
# Set POSTGRES_MAINTENANCE_USER and POSTGRES_MAINTENANCE_PASSWORD privately.
tmp/phase5-venv/bin/codementorai configure-local-maintenance
tmp/phase5-venv/bin/codementorai retention refresh_tokens --limit 500
tmp/phase5-venv/bin/codementorai retention sessions --limit 500
# Add --apply only when authorized to delete or reduce the selected operational batch.
```

By default, retention reports the number eligible in one batch, with no writes. `--apply` runs one transaction per category, serialized with other cleanup batches and bounded by statement and lock timeouts. Recheck eligibility on writes. Limits permit 1–1,000 rows, default 500. Use `--days` to select a retention interval within the limits. Schedule through a local operator-controlled task when usage requires it. Start with daily dry runs, execute only approved categories and monitor counts or failures.

| Category | Default and effect |
| --- | --- |
| `login` | Delete counters seven days after expiry. |
| `refresh_tokens` | Delete token digests only after their session's natural expiry plus seven days, including revoked sessions. Both active and consumed digests are retained during the replay window. |
| `sessions` | Delete expired families after seven days once all token rows have been retired. Run token cleanup first. |
| `join_codes` | Delete code digests seven days after expiry. Revoked codes are kept through their original expiry plus retention. |
| `jobs` | Delete terminal unclaimed job rows 30 days after grading completes. Submissions, idempotency keys, scores and test results remain. |
| `diagnostics` | Reset terminal diagnostic attempt counts after 30 days. Keep saved categories, evidence and provenance required by existing behavior and schema. |
| `audit` | Delete audit rows after 365 days by default. Override requires at least 30 days. Adopt an approved audit policy before pilot use. |

All other categories have a one-day minimum after their expiry or completion. Educational data and analysis results remain outside these delete privileges. Primary retention was not applied in Phase 5. Before pilot use, approve actual schedule, academic data retention, and the lifetime of diagnostic metadata. Database grants permit operational table operations independently of the CLI, so restrict the maintenance role to authorized operators.

## Practice and application limits

Standalone Run Code is deferred. The current queue is keyed to immutable graded submissions and the worker records academic grades and diagnostics. Safe public-only practice needs a distinct job classification, public-case binding and scheduling limits that cannot affect graded results or analytics. The normal Submit action remains available.

The production Vite build continues to warn about the lazy Monaco bundle. Analytics and chart code load separately and progress refreshes on entry after new grades. Browser and workload tests cover local behavior only. Release readiness still requires identity and hosting policy, retention approval and scheduling, sustained worker and runner testing, and deployment isolation.
