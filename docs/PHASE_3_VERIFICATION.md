# Phase 3 verification · 16 December 2026

Windows, Python 3.14.3, Node v25.6.1. Clean starting tip 7b4e92f302fccbeaa7556804f5488e0b52581339 matched remote Phase 2. Baseline python -m pytest -q passed 134 tests with one warning. Branch feat/phase-3-intelligence-gateway includes earlier phases.

## Reproduction

Run from the repository root. Python below is .venv-phase3/Scripts/python.exe for application checks. Audit and secret tools run from the host. Successful checks returned 0.

| Command | Observed |
| --- | --- |
| python -m coverage run --source=backend,risk_engine.counterfactual,risk_engine.concentration.systemic -m pytest -q | PASS 149 tests, 15 added, no warning in isolated environment |
| python -m coverage report --include="risk_engine/*" | PASS 92% of 616 statements in the selected engine modules, Phase 2 recorded 91% |
| python -m coverage report --include="backend/api/gateway.py,backend/services/gateway.py,backend/services/fixtures.py" | PASS 312/323 statements, 97%. Neither figure is repository-wide |
| python -m scripts.gateway_smoke | PASS live Uvicorn HTTP, results below |
| python -m compileall -q backend nexus_domain ai_engine discovery_engine risk_engine graph tests scripts | PASS |
| python scripts/validation/validate_architecture.py | PASS architecture OK |
| python scripts/demo.py --check --backend-port 18341 --frontend-port 18342 | PASS backend /health and frontend / both 200 without Docker |
| npm --prefix frontend run lint | PASS |
| npm --prefix frontend run typecheck -- --incremental false | PASS |
| npm --prefix frontend run build | PASS production build |
| npm --prefix frontend audit | PASS 0 vulnerabilities |
| python -m pip_audit --path .venv-phase3/Lib/site-packages --progress-spinner off | PASS no known vulnerabilities |
| python -m pip_audit -r requirements-phase3.lock --no-deps --disable-pip | PASS no known vulnerabilities. Pins lack artifact hashes |
| python -m detect_secrets scan | PASS no findings on tracked files. Also scanned new files explicitly |
| git diff --check | PASS Windows line-ending notices |

## Observations

The live SYNTHETIC register-v1 replay loaded 90 nodes. Shared TSP affected 12 institutions and 12 critical services, weighted impact 60, with 38 indeterminate services. Every outage evidence lookup succeeded. A second session received 404 reading the first run. On complete-v2 the correlated backup left impact 5. An independent hypothetical backup reduced it to 0 and restored service:demo:upi. HTML returned 200. Both baseline hashes remained unchanged. No model service participated.

backend/tests/test_gateway.py covers invalid and expired credentials, denied public writes and scoped calls, isolated uploads, report escaping, missing evidence, invalid inputs, resource limits, concurrent replay and mitigation evidence. These checks do not establish production security.

Host audit failed before isolation. certifi 2026.7.22 had PYSEC-2026-4320 affecting runtime trust material. pip 25.3 had installer advisories PYSEC-2026-1796, PYSEC-2026-2875, PYSEC-2026-2876, PYSEC-2026-196 and PYSEC-2026-3721. The isolated environment used certifi 2026.11.20 and pip 26.3.1. Upgrade pip separately. Host packages were left untouched.

NOT RUN here — hosted deployment, distributed load tests and Linux CI matrix. DEFERRED — persistent storage, production identity, live model orchestration and frontend integration. See [deployment](DEPLOYMENT.md), [fixtures](DEMO_FIXTURES.md), [tool contracts](AGENT_TOOL_CONTRACTS.md) and [evidence](EVIDENCE_MODEL.md).
