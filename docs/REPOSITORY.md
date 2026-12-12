# Repository and artifact policy

The Phase 1.6 baseline is a local Git repository on `main`. Track the Phase 0 source, frozen release bundle and small reproduction fixtures in regular Git. Remote configuration and publication require a separate decision about repository ownership, visibility, licensing and dataset provenance.

## What belongs in Git

| Material | Strategy |
| --- | --- |
| `ml/models/frozen_v1/` | Track the entire manifest-covered bundle together. It includes the joblib, ordered feature schema, diagnostic config, dependencies, archived feature code and reference and training snapshots. The joblib is 1,240,290 bytes and the largest bundled dataset is 461,662 bytes. Git LFS adds an external dependency without a current size requirement. |
| Root-level model and configuration copies | Retain the matching Phase 0 copies for historical scripts. `retest_challenge.py` loads the top-level model and schema. Identical contents share Git object IDs. Runtime inference uses the frozen path. |
| `ml/data/`, `ml/validation/`, `ml/knowledge_base/` | Keep curated datasets, reference solutions, input/output fixtures, labeled benchmark submissions and hint templates. Review provenance and usage rights before distributing them. |
| `ml/results/` | Retain the existing small Phase 0 CSVs and the archived `independent/benchmark_log.txt`. Use an ignored temporary destination or an approved new evidence path for subsequent runs. |
| Local and generated files | Ignore virtual environments, bytecode, editor state, dependencies, build products, credentials, databases, scratch files and generated logs. The local ML virtual environment accounts for about 428 MiB. |

The [.gitattributes rules](../.gitattributes) prevent text normalization for the frozen bundle so cross-platform Git checkouts preserve manifest bytes. [Git attributes reference](https://git-scm.com/docs/gitattributes).

## Verify the frozen candidate

```bash
(cd ml/models/frozen_v1 && sha256sum --check --strict SHA256SUMS)
```

Expected model SHA-256 is `a7efe6f0076f5675f0fe1dca22266827eb3572d41ae44ef95800f79cef9dc670`. Resolve integrity failures before loading and use trusted joblib artifacts. Use an authorized versioned bundle for any future candidate. Evaluate external artifact storage if future releases materially increase size or have stricter access requirements.
