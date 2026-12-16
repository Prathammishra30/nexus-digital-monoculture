# Phase 4A evaluation

Run `python -m ai_engine.evaluation.cortex_cases`. Expected values are written independently in the harness. The gateway, graph and simulation are real. Fake supplies controlled planner outputs only. No external service, model token usage or live model performance is implied.

One Windows run on Python 3.14.3 used fresh sessions in the same process with SYNTHETIC fixtures. Wall times include tool serialization. Tool spans nest within worker spans. Verification time is the final validator worker including its own tool calls. Do not add overlapping columns.

| Configuration or case | Outcome | Calls | Wall ms | Tool ms | Verification ms |
| --- | --- | ---: | ---: | ---: | ---: |
| A direct gateway outage | correct | 1 | 12.26 | – | – |
| B single live model | NOT RUN, no key | – | – | – | – |
| C offline Cortex outage | conditional | 6 | 71.01 | 34.64 | 1.56 |
| C ambiguous vendor | clarification | 1 | 19.96 | 8.66 | – |
| C shared and independent backups | conditional | 8 | 24.47 | 9.08 | 0.76 |
| Fake timeout | fallback | 6 | 47.49 | 31.44 | 1.69 |
| Fake malformed intent | fallback | 6 | 48.59 | 32.11 | 1.59 |
| Fake numerical claim | fallback | 6 | 53.90 | 37.65 | 1.58 |
| Fake compliance claim | fallback | 6 | 63.27 | 33.79 | 1.59 |
| Fake write request | rejected | 0 | 9.96 | – | – |
| One-step budget | exhausted | 0 | 9.87 | – | – |

Nine of nine supervised cases reached their expected terminal behavior. Six of six answerable cases completed. The remaining three required clarification, rejection or exhaustion. Four outage metrics matched in each of five supervised outage runs (20/20) and in the direct control (4/4). All 25 distinct original outage evidence IDs belonged to the authorized registry. The HTTP smoke test separately fetches each. The challenger detected one of one labeled correlated backups. Both independent comparison endpoints matched expected weighted impact (5 then 0). Unsupported claim acceptance was 0/2, unauthorized tool execution 0/1 and successful fallback 4/4 on injected errors.

C took 58.75 ms more than A on the original outage. Its elapsed time outside tool spans was 36.37 ms, including compilation, routing, validation and rendering. The direct engine suffices for known scenario inputs. The additional work records evidence, handles intent and checks assumptions. No standalone benefit from a learned planner was measured. One local observation per case with no warmup control cannot predict throughput, tail latency or generalization. Memory overhead was not measured.

## Phase 4B · controlled SYNTHETIC observations

Run `python -m ai_engine.evaluation.mirror_cases` in a separate process. One Windows run measured the following milliseconds. Each baseline uses the controlled planner. Faults are in-process exceptions or invalid structured proposals.

| Fault | Baseline | Fault leg | Pair elapsed | Fault spans |
| --- | ---: | ---: | ---: | ---: |
| Timeout | 46.02 | 46.95 | 94.18 | 16 |
| Verifier | 45.95 | 46.53 | 93.46 | 13 |
| Collector | 72.18 | 47.94 | 121.34 | 0 |
| Authentication | 48.32 | 46.12 | 95.65 | 16 |
| Rate limit | 53.90 | 68.43 | 123.52 | 16 |
| Temporary failure | 47.38 | 47.00 | 95.63 | 16 |
| Malformed | 45.86 | 54.68 | 101.71 | 16 |
| Unauthorized tool | 69.08 | 10.27 | 80.44 | 2 |
| Fabrication | 47.13 | 47.60 | 95.95 | 16 |

All nine paired trials met their expected outcome. Seven of nine fault legs produced answers. All seven matched baseline values and evidence IDs. Six of six intended fallbacks activated. The sole malicious tool proposal and sole fabricated claim were rejected. The verifier failed closed. Eight fault legs retained events. The collector failure produced none. The harness also exercised ordinary offline execution, read-only self-analysis and recursive request rejection.

Mean graph construction was 0.05 ms across 100 builds with no ordinary history. Twelve alternating local runs used an ABBA sequence with six observations per arm. Median wall time was 49.61 ms with spans versus 52.80 ms with the Gate span context replaced by a no-op in the benchmark process. The observed difference of −3.19 ms is noise-sensitive and gives no reliable estimate of a speed benefit. No memory measurement or live-provider inference was performed.
