# PostgreSQL grading worker

Run one worker for supervised loopback development. From `backend/`, configure the private environment, apply the release schema, and refresh runtime permissions:

```sh
tmp/phase5-venv/bin/python -B -m alembic upgrade head
tmp/phase5-venv/bin/codementorai configure-local-runtime
tmp/phase5-venv/bin/python -B -m codementorai.submissions.worker
```

Use the same locked interpreter as the API. The worker checks schema and grants before polling and uses the existing restricted runtime role. A distinct worker role with column-level grants is a future deployment hardening option. Keep the migration identity out of runtime database connections. Stop the foreground worker with Ctrl-C, or send SIGTERM to the worker process. It stops claiming work and lets the current bounded batch finish. The process emits structured startup, attempt, failure and shutdown events without source, fixture data, raw exceptions, or credentials. Monitor queue age and counts by submission status with an authorized database connection. Use API polling for learners.

## Queue and scoring

- Admission creates exactly one job per submission. Each worker processes one job at a time. The claim transaction takes the job row with `FOR UPDATE SKIP LOCKED`, records a fresh random fencing token, increments attempts, and starts a 300-second database-clock lease. Source and ordered tests are captured in the claim and the database session closes before runner execution. When a lease expires, another worker may claim the job. An abandoned third attempt terminates on the next poll.
- Finalization locks the job, then checks token, lease expiry, and current lifecycle. It writes case results and the submission grade together. A stale or repeated finalization changes nothing. Grading results have unique submission/case keys. A transient runner failure requeues with 2- and 4-second backoff. The third unsuccessful attempt terminates with the safe infrastructure code. Database errors can leave a lease outstanding until recovery. A crash can repeat executions, while a stale attempt cannot replace the persisted result.
- The private Piston adapter runs Python 3.12.0 or C 10.2.0 against the exact published case snapshot. Up to 20 calls per attempt, with 10 seconds and 256 MiB for compile and 2 seconds and 128 MiB for execution. Calls have a 15-second transport cap, a 128 KiB response ceiling, and a 260-second attempt budget. The local Piston installation also bounds its stdio buffers. Requests append one newline to stdin and compare trimmed stdout with trimmed expected output. The first execution error in case order takes precedence for the aggregate verdict. The score is the percentage of cases passed rounded to two decimals, including when some cases fail to execute.
- Recognized Piston timeouts and explicit programming failures complete the job. Python interpreter syntax diagnostics are reported as compile errors. Ambiguous memory kills are reported as runtime errors. Unavailable, malformed or unrecognized runner responses trigger the infrastructure retry path. Only bounded evidence (2,048 characters per stream) is persisted. Future isolated inference can read the internal submission/case evidence and join the immutable fixtures. No model is loaded here.
- Revision `0006` adds submissions, jobs and case results. A trigger protects accepted source and version identity and enforces publication on insert. Composite foreign keys tie the assignment and language to its version and each case result to an exact submission/version/position. Downgrade drops submission and grading records. Exercise downgrades on disposable databases only.

This is a supervised local worker, with one slot per process and no cluster-wide runner concurrency allocator. A timed-out client call or killed worker can leave Piston executing until its own limits apply. Production still requires runner isolation, retention approval and scheduling, and sustained multi-worker testing. Local operators can use the separately authorized [retention CLI](SECURITY_AND_LIMITATIONS.md). Worker supervision and alerting are deferred.
