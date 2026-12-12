# Project requirements

## Source and scope

The Phase 0 review was accepted, and Phase 1.6 authorizes documentation and a local Git baseline. The `docs/` directory was empty at the start of this milestone. The requirements below derive from the user's Phase 1.6 brief, the accepted audit, the existing prototype contracts, and the held-out benchmark. The [architecture](ARCHITECTURE.md) and [backend plan](BACKEND_PLAN.md) identify product decisions that still need review.

## Product requirements

| ID | Requirement |
| --- | --- |
| R1 | Learners can read authorized published assignments, submit Python or C source, and retrieve their own submission status, verdict, score and allowed test evidence. Resolve the assignment version and language on the server. |
| R2 | Grading uses versioned server-owned test cases and a documented stdin, output and verdict contract. Compile errors, runtime errors, timeouts and wrong answers are learner outcomes. Runner, queue and database failures appear as infrastructure failures. |
| R3 | Offer up to three progressive hints from a saved grade. Reveal input, expected and actual output, and bounded error text only for permitted public examples. Hidden cases contribute to aggregate results. Keep their raw data, per-case outcomes and reference source out of learner responses. |
| R4 | Configurable Python model feedback is advisory for controlled academic demonstrations. Keep it disabled by default for unrestricted production. Preserve the frozen 0.50 prediction and 0.70 similarity thresholds and use generic feedback for ineligible submissions, including C wrong answers and unavailable inference. The deterministic grade remains usable when diagnosis fails. |
| R5 | Provision accounts through an administrator. Use email and password for admin, teacher and student roles, enforce temporary password changes, and require authenticated, authorized access to submissions and assignment authoring. Apply resource ownership or assignment scope in addition to role checks. Use dedicated response schemas for each audience. |
| R6 | Keep Piston private and learner execution outside the API and database host. Limit source, test count, output, concurrency and elapsed job time. Establish the intended isolation, resource and access controls before learner traffic. |
| R7 | Preserve Phase 0 files and benchmark evidence. Keep release artifacts immutable and verify all manifest checksums. Review actual held-out results and limitations before enabling ML suggestions. |

## Acceptance and open policy decisions

- Validate Python and C grading against the Phase 0 baseline, including errors and timeouts. Test abuse controls, ownership, hidden-data handling, retry behavior and the effect of a model outage on grades.
- Agree on assignment visibility and membership, retention and deletion policy, quotas and the runner deployment model before a pilot. The approved identity scope uses administrator provisioning. Staff MFA and external email delivery are deferred.
- Decide which assignments may opt into advisory feedback using new authorized evaluation evidence. Preserve the benchmark targets and results in [project status](../PROJECT_STATUS.md).
