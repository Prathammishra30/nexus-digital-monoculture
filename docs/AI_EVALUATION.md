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
