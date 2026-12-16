# Phase 4C verification · 17 December 2026

Clean fetched Phase 4B branch and remote SHA git:5317a222227d138386d2a4bdd085c9239663afbf. Work branched to feat/phase-4c-oracle. Windows, Python 3.14.3, Intel Core i7-13650HX, two CPU training threads. NVIDIA RTX 4060 Laptop hardware present. Installed torch 2.15.0+cpu reported CUDA unavailable. No system driver changes.

## PASS · exit 0 unless marked otherwise

Ordinary commands use .venv-phase4. Research commands use .venv-oracle with requirements-oracle.lock. Host Python provides audit and scanning utilities.

| Command | Observation |
| --- | --- |
| python -m pytest -q | Baseline 197 passed |
| python -m research.oracle.dataset | All 136 synthetic graphs and 5,129 exact labels regenerated. Initial run 2.93 s |
| python -m research.oracle.train | Six training runs, 8.24 s including data preparation. Six weight files recorded |
| python -m research.oracle.evaluate | Exhaustive held-out comparison completed. Neural eligibility false |
| python -m research.oracle.replay | All six CPU histories and checkpoint hashes reproduced. All held-out selections matched |
| python -m research.oracle.demo | Loaded gfsrt-73, executed four pair simulations, checked 20 claims and exercised fallback |
| python -m coverage run --source=ai_engine,backend,risk_engine.counterfactual,risk_engine.concentration.systemic -m pytest -q | Ordinary environment 219 passed, one optional module skipped |
| python -m coverage report --include=ai_engine/oracle/features.py,ai_engine/oracle/registry.py,ai_engine/oracle/ranking.py,backend/api/oracle.py | Ordinary Oracle modules 182/205 statements, 89% |
| python -m coverage run --data-file=.venv-oracle/oracle.coverage --source=ai_engine.oracle,backend.api.oracle -m pytest -q --tb=short | Research environment 223 passed |
| python -m coverage report --data-file=.venv-oracle/oracle.coverage | 234/244 statements, 96% for Oracle runtime and API, excluding training scripts |
| python -m compileall -q backend nexus_domain ai_engine discovery_engine risk_engine graph tests scripts research/oracle | PASS |
| python scripts/validation/validate_architecture.py | OK |
| python -m scripts.gateway_smoke | Loopback HTTP. Oracle and controlled missing checkpoint plus all previous workflows passed |
| python -m ai_engine.evaluation.cortex_cases | Existing cases passed |
| python -m ai_engine.evaluation.mirror_cases | Existing cases passed |
| python scripts/demo.py --check --backend-port 18341 --frontend-port 18342 | Backend and frontend HTTP 200 without Docker |
| python -m pip_audit -r requirements-phase4a.lock --no-deps --disable-pip | Zero known vulnerabilities |
| python -m pip_audit -r requirements-oracle.lock --no-deps --disable-pip | Zero known vulnerabilities. Neither lock pins distribution hashes |
| npm --prefix frontend audit | Zero known vulnerabilities |
| npm --prefix frontend run lint | PASS |
| npm --prefix frontend run typecheck -- --incremental false | PASS |
| npm --prefix frontend run build | Production build passed |
| git diff --cached --check | Clean |
| python -m detect_secrets scan | No remaining findings after verifying and labeling commit and artifact hashes |

One NetworkX warning in both suites describes directed graph hash behavior since version 3.5. Comparisons run within a single locked version. Early generation rejected uppercase service identifiers. The generator now uses lowercase typed IDs. An early import failed during environment installation. The completed environment passed pip check. The secret scanner initially flagged 419 hexadecimal strings. Verified simulator revision, snapshot, wiring, label, manifest and weight digests are stored with explicit algorithm or Git prefixes. No scanner rule was disabled.

## Observations and limits

In the authorized SYNTHETIC register, 15 dependencies produced 105 pairs. The experimental model, controlled fallback and ordinary ranking each selected four. All three found region:synthetic-region-west plus vendor:cbs-provider-g with impact 60, 12 affected institutions, 12 critical services unavailable and 38 indeterminate. No claim is made about the 101 untested pairs. Controlled fallback was a local artifact failure, not an external provider failure.

One fresh-process observation measured 1.72 s for backend.app.main import using perf_counter and confirmed torch was absent from sys.modules. Windows PeakWorkingSet64 was 115,597,312 bytes after ordinary import, 304,566,272 bytes after the research demo and 353,046,528 bytes during a separate CPU retraining replay. These process-wide peaks cover different workloads. In one research demo, feature extraction took 5.57 ms, load 13.07 ms and neural inference 3.16 ms. See [benchmark and decision](ORACLE_EVALUATION.md) for warm comparisons.

NO-GO for default neural deployment. GPU training and memory measurements NOT RUN. Triple failures, ONNX, scale testing, frontend changes and deployment DEFERRED.
