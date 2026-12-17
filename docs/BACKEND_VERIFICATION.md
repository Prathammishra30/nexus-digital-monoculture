# Backend verification · Phase 5B.1 · 17 December 2026

## Reconciliation

Checked out the clean Phase 5A tip before integration. The 46-file difference from remote main covered the observatory, gateway additions, scripts, CI, documentation and captures. The earlier phase commits were ancestors. All 13 PNGs have 1920 × 1080 dimensions. Inspected the eleven page sections, gateway and research code. Independent counts from the immutable graph were 25 institutions, 50 services, eight direct vendors, four sub-vendors and three regions, with 112 edges. The smoke test reproduced 12 affected institutions, 12 critical services unavailable, 38 indeterminate services and 60 weighted points. Only the separate synthetic mitigation fixture reduced 5 to 0.

Recomputed SHA-256 for all six repository checkpoints, loaded the files through the registry and counted parameters in .venv-oracle. Three feature transformers each have 22,449 parameters, two layers and four heads. Three MLPs each have 5,361 parameters. The manifest sums to 136 graphs and 5,129 exact pairs. Recorded transformer Recall@4 means are 0.71875 and 0.70833 on test and regional families. Structural pruning scored 1.0 on both. These are artifact checks, with no retraining. Oracle V1 remains experimental with a NO-GO decision.

## Command results

PowerShell on Windows. Python 3.14.3, Node 25.6.1, npm 11.9.0. Use .venv-phase4 for the ordinary commands, .venv-oracle for optional tests and host Python for audits. See [browser configuration](PHASE_5A_VERIFICATION.md) for loopback test URLs and the Chrome channel. The browser rerun used a fresh temporary NEXUS_STATE_DIR without overwriting tracked captures.

| Command | Exit | Observed result |
| --- | --- | --- |
| `python -m pytest -q` before integration | 0 each | PASS 222 lightweight with one skip and 226 neural |
| `python -m pytest -q --tb=short` after implementation | 0 each | PASS 236 lightweight with one optional skip and 240 neural. Both include the directed-graph hash warning from NetworkX. Counts overlap |
| `python -m pytest -q backend/tests/test_maturity.py --tb=short` | 0 | PASS 14 new checks including private-pipe recovery across two independent interpreters, same-session concurrency, separate owners, rollback, immutable snapshot recovery, stale revision, capacity, expiry, deletion, public-mode isolation, migration, pagination, OpenAPI and logging |
| `python -m compileall -q backend nexus_domain discovery_engine ai_engine risk_engine graph tests scripts` | 0 | PASS |
| `python scripts/validation/validate_architecture.py` | 0 | PASS |
| `python -m scripts.gateway_smoke` | 0 | PASS with real loopback HTTP, both synthetic graphs, HTML report and fallback |
| `python -m ai_engine.evaluation.cortex_cases` and `python -m ai_engine.evaluation.mirror_cases` | 0 each | PASS existing offline assessments |
| `npm run test`, `npm run lint`, `npm run typecheck`, `npm run build`, `npm run e2e` in frontend | 0 each | PASS before and after implementation. Six unit/component checks and eight production-browser workflows. Latest browser suite 18.8 seconds. Negative cases assert expected console failures and both report formats were downloaded |
| `python scripts/demo.py --check` | 0 | PASS backend and frontend HTTP 200, Docker-free. The baseline shutdown printed a Windows connection reset once. Final check succeeded |
| `python -m pip_audit -r requirements-phase4a.lock --no-deps --disable-pip` and same command with requirements-oracle.lock | 0 each | PASS no known vulnerabilities. Distribution hashes remain unpinned |
| `npm --prefix frontend audit` | 0 | PASS no known vulnerabilities |
| `python -m detect_secrets scan` | 0 | PASS tracked files, empty results |
| `git diff --check` and `git diff --cached --check` | 0 each | PASS |
| `python -m scripts.benchmark_gateway` | 0 | PASS measured below |

**Resolved failure.** Initial combined suites exited 1 with 17 failures each. Additional test clients consumed the same server's rolling 240-request limit, returning 429 during later modules. The maturity fixture now installs an isolated admission counter for each test server. A dedicated test checks rejection at the real limits. No production quota increased.

**NOT RUN** Live cloud providers, optional Neo4j, real institutions, production authentication, external load or public deployment. **DEFERRED** V2 agent, retrieval and neural experiments and the two recording tours belong to later subphases. Git integration is tracked [separately](GIT_INTEGRATION_REPORT.md).

## Reproducible local workload

Intel Core i7-13650HX, 20 logical processors. The script uses FastAPI TestClient with real ASGI execution and the offline planner. Each serial round issues two fresh public synthetic sessions. The main graph has 90 nodes and 112 links. Mitigation uses seven nodes and six links. Each call measures request through response receipt, excluding session creation and client JSON parsing. Graph load means retrieval and serialization of an installed graph. The multi-target case fails Shared TSP C and CBS Provider A. The final stage uses two concurrent owners and ten paired simulations. No network load, external model calls or extrapolated throughput.

Milliseconds, nearest-rank percentiles. The p95 for twelve samples is the sample maximum. Timings vary with local contention. The first run used the same workload script against Phase 5A process-only state. Both runs had zero failures among 116 measured calls apiece.

| Operation | n | Phase 5A p50 / p95 | Phase 5B.1 p50 / p95 |
| --- | ---: | ---: | ---: |
| Graph read | 12 | 11.35 / 13.99 | 7.48 / 25.91 |
| Single dependency | 12 | 13.73 / 30.79 | 19.55 / 43.54 |
| Two dependencies | 12 | 14.05 / 16.40 | 18.10 / 23.05 |
| Concentration | 12 | 2.87 / 3.62 | 2.84 / 3.12 |
| Mitigation | 12 | 5.66 / 14.91 | 10.48 / 14.37 |
| Evidence | 12 | 1.78 / 2.50 | 2.18 / 2.39 |
| Investigation | 12 | 51.95 / 67.61 | 55.25 / 74.04 |
| JSON report | 12 | 13.10 / 13.79 | 6.73 / 8.32 |
| Two concurrent clients | 20 | 27.64 / 53.07 | 40.91 / 59.71 |

The initial SQLite implementation opened a connection on each operation. Single-failure p50 was 33.69 ms and investigation p50 was 101.04 ms. Connection reuse with serialized writes, full synchronous WAL and graph caching improved these observations. Durable writes still cost time against the memory-only baseline. Process CPU time was 2.031 seconds in the final run against 2.000 seconds initially. The closed synthetic database occupied 2,940,928 bytes after 26 issued sessions. These observations include cold operations and cannot establish production capacity.
