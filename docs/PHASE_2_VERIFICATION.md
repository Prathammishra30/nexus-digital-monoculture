# Phase 2 verification · 16 December 2026

This record covers local execution on `feat/phase-2-counterfactual-engine`.
The baseline branch `phase-1-institution-vendor-register` was pushed and
verified at `aa82c66fea2de887b575fbaf4984f98fee9c831f`. Fetched `main`
was `106be1f`. The original suite passed 29 tests with one Starlette warning.
The following checks apply to the work in progress. Security findings remain open.

## Replay the synthetic examples

From the checkout root run `python -m scripts.counterfactual_demo` for all six
examples or append the name in the table. The CLI uses the bundled register,
scenario configuration and `tests/systemic_fixtures.py`. No provider credentials,
Docker or external services are needed after installation.

| Example | Observed result |
| --- | --- |
| `shared_tsp_outage` | PASS. 12 institutions and 12 critical UPI instances unavailable. Weighted impact 12 × 5 = 60. The remaining 38 instances are indeterminate due to unknown hosting dependencies. |
| `common_mode` | PASS. Paths from `vendor:primary` and `vendor:backup` reach `cloud:shared`. Its failure disables both providers and the service, counted once. |
| `mitigation` | PASS. The independent CBS fixture goes from one unavailable service to zero, weighted impact 5 to 0. In the register, adding the switch backup changes 12 UPI services to indeterminate. All 50 are then indeterminate. Confirmed unavailable weight goes from 60 to 0, with zero demonstrated restorations and no percentage improvement reported. |
| `minimal_failure_sets` | PASS. Both singleton failures preserve the redundant service. The pair {`vendor:primary`, `vendor:backup`} disables it. Search completed within the size-two bound. |
| `ai_provider` | PASS. Modeled Cortex availability survives loss of the external planner and fails upon loss of both planners. This synthetic graph exercises no runtime provider or telemetry. |
| `invalid_inputs` | PASS. The CLI reports rejected malformed, absent, cyclic and over-budget inputs. Unknown backup readiness produces an indeterminate service. |

## Verification gates

| Check | Observed status |
| --- | --- |
| Python compilation and architecture validator | PASS. Reproduce with `python -m compileall -q backend nexus_domain ai_engine discovery_engine risk_engine graph tests scripts` and `python scripts/validation/validate_architecture.py`. |
| `python -m pytest -q` | PASS. 134 tests, one Starlette TestClient warning concerning httpx. The warning remains visible. |
| `python -m coverage run --source=risk_engine.counterfactual,risk_engine.concentration.systemic -m pytest -q` then `python -m coverage report -m` | 91% of 616 statements in this scope. Engine 90%, mitigation 93%, register concentration 89%. This excludes graph adapters, domain contracts and other packages. |
| `python scripts/demo.py --check` with fresh ports | PASS. The existing backend and frontend started without Docker. This checks startup only. |
| In `frontend` run `npm run lint`, `npm run typecheck` and `npm run build` | PASS. ESLint CLI replaces the obsolete `next lint` script. |
| Frontend dependency audit | Initial audit failed on Next.js, sharp and source-map-js. Next.js was upgraded from 16.3.6 to 16.5.2 and the lockfile updated with `npm audit fix`. Subsequent full `npm audit` reported zero known vulnerabilities at execution time. |
| Host environment pip audit | FAIL. Findings in pip and certifi. The environment includes tools beyond project requirements. Retest in a clean locked environment. |
| Secret scan | `detect-secrets` on the intended staged files returned zero potential findings. An earlier wider scan flagged an example placeholder in `.env.example` and generated TypeScript metadata. The placeholder was checked and the generated file excluded. |

The independent Boolean oracle enumerates truth assignments on seeded small
acyclic graphs. Separate tests exercise unknowns, concurrent replay, duplicates,
path bounds, hash integrity, budget exhaustion and scenario trade-offs.
No live Neo4j, deployed API or real AI integration was tested.

## Observed benchmark

Run `python -m scripts.benchmark_counterfactual --repeat 5`. The table records
median elapsed milliseconds using `perf_counter_ns` in one process after one
warmup per operation. Windows 11, Intel64 Family 6 Model 183 Stepping 1,
20 logical CPUs, Python 3.14.3, NetworkX 3.7, Pydantic 2.13.5.

| Synthetic graph (nodes / edges) | Build | Single | Multiple | SPOF | Common mode | Minimal sets | Mitigation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 25 banks (90 / 112) | 32.3050 | 0.8745 | 1.0249 | 9.6798 | 0.0214 | 2.7319 | 16.8791 |
| 250 banks (765 / 1,012) | 317.5295 | 6.6904 | 8.8219 | 84.0791 | 0.2083 | 21.4303 | 177.3244 |
| Shared upstream (5 / 5) | 0.6309 | 0.0543 | 0.0832 | 0.2386 | 0.1537 | 0.4335 | 0.7473 |
| Independent alternatives (4 / 3) | 0.4416 | 0.0460 | 0.0771 | 0.0973 | 0.0092 | 0.2275 | 0.6599 |

Build includes loading or generation, snapshot and engine construction.
The expanded register repeats ten cohorts with the same suppliers. The
SPOF threshold is one institution. Each comparison edits one service.
Register graphs lack alternative groups, so their common-mode timings
measure the scan alone. The two small graphs exercise alternatives.

Concurrent tests and benchmarking may inflate timings. A separate run
measured 38.3319, 1.6293, 2.3310, 26.3532, 0.0512, 6.7158 and 21.7150 ms
for the 25-bank graph in the same column order, and 264.0102 ms build and
8.5756 ms single failure for the expanded graph. These synthetic measurements
cannot establish production capacity.

## Integration limits

Phase 3 still needs authenticated snapshot selection, per-session isolation,
bounded uploads, safe errors and escaped report rendering. Treat unknown
regional links and unverified register entries as limitations. Keep synthetic
examples separate from live banking data. No regulatory conclusion follows
from these simulations.
