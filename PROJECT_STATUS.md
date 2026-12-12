# CodeMentorAI project status

**2026-12-12 · Phase 0 accepted · Phase 1.6 repository foundation**

## Completed milestones

| Milestone | Evidence |
| --- | --- |
| Phase 0 execution and grading feasibility | The local Piston runner handled Python 3.12.0 and C 10.2.0. Nine direct cases covered ordinary execution, input, error and timeout behavior. Core integration passed **18/18** checks. |
| Phase 0 inference and hints | Frozen Python Random Forest candidate v0.1.0 with 34 ordered structural features. Inference passed **15/15** checks and the hint engine passed **36/36**. All **13/13** frozen SHA-256 entries verified. |
| Phase 0 environment and review | Ubuntu 22.04.5 on WSL2, Python 3.10.12 and Docker 29.10.1. All 19 ML dependency pins matched the venv and `pip check` passed. The user accepted the initial verification. |
| Phase 0 held-out evaluation | Evaluation and evidence are archived. The evaluation missed several acceptance targets. Model quality remains open for learner-facing diagnosis. |
| Phase 1.6 project foundation | Documented product requirements, application design, backend sequence and artifact policy. Established the local `main` repository and initial source/evidence baseline. The `docs/` directory was empty before this work. |

## Actual held-out benchmark

The [archived log](ml/results/independent/benchmark_log.txt), [per-submission results](ml/results/independent/benchmark_results.csv) and [confusion matrix](ml/results/independent/confusion_matrix.csv) record 69 valid submissions out of 70. The ten named held-out problem families are separate from the frozen reference families. One erroneous leap-year submission passed every test, failed benchmark validity and was excluded from classification accuracy. The Phase 0 verification used the archived benchmark and ran the smoke suites locally.

| Metric | Archived result | Target |
| --- | --- | --- |
| Classification accuracy on 49 valid supported errors | 69.39% | 80% · missed |
| Macro F1 on valid supported errors | 0.6759 | 0.75 · missed |
| Overall displayed diagnostic accuracy | 86.11% | 90% · missed |
| Supported diagnosis coverage | 68.00% (34/50) | 70% · missed |
| Correct submissions accepted | 10/10 | 10/10 · met |
| Unsupported errors assigned `unknown` | 8/10 (80%) | 80% · met |

Among accepted supported diagnoses, 31/34 were correct (91.18%). That figure uses a narrower denominator than overall displayed accuracy. Variable-update recall was 3/10. The roughly 97.7% accuracy in the earlier structural experiment describes its own experiment data. The curated held-out sample is small. The frozen candidate is Python-only, reference-dependent and optional. C, unsupported and low-confidence cases receive generic feedback. Grading remains deterministic.

## Open concerns

| Concern | Implication |
| --- | --- |
| Current Piston deployment | The verified container is loopback-bound, privileged and uses a mutable image tag. Learner traffic requires approved private runner isolation, pinned deployment and resource controls. |
| Blocking prototype execution | The integrated driver calls Piston serially per case and lacks an aggregate deadline or typed infrastructure errors. Bound work in the grading worker. |
| Inference and language drift | The loader modifies process-global imports and reference state. The Phase 0 parser is Python 3.10 while Piston executes Python 3.12. Isolate the loader and test syntax compatibility and fallback. |
| Grading and data disclosure | Define output comparison, error precedence, hidden-result projection, staff visibility and source retention. Resolve tests and references from trusted assignment versions. |
| Missing product source documents | Phase 1.6 docs derive from the accepted audit and workspace evidence. Confirm identity provider, user and assignment scope, privacy policy and production deployment constraints with the project owner. |

## Remaining work

1. Review the [proposed architecture](docs/ARCHITECTURE.md) and [backend plan](docs/BACKEND_PLAN.md), including pilot authentication and authorization decisions.
2. Scaffold the approved backend and establish PostgreSQL, SQLAlchemy, Alembic and CI. Implement authentication and scoped RBAC.
3. Add versioned assignments, deterministic grading, private Piston integration, the submission API and durable worker jobs.
4. Integrate advisory frozen inference and progressive hints. Verify failure fallback and hidden-data boundaries.
5. Build the frontend against the reviewed API contract. Verify performance, recovery, access controls and runner isolation before opening a pilot.
