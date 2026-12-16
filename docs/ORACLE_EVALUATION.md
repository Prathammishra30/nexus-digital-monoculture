# Oracle evaluation protocol

## Decision rule fixed before held-out evaluation

Primary target is exact criticality-weighted unavailable service impact. K = 4 exact pair simulations per method per graph. Consequential pairs are the first four exhaustive results sorted by decreasing impact, ties by lexicographic pair ID for all methods. Report Recall@4 against this fixed set and linear-gain NDCG@4. Also report sum of top-four impacts recovered, best verified impact, misses and costs. Zero-gain ratios are undefined and excluded.

To advance, the mean GFSRT Recall@4 across three training seeds must exceed the strongest non-transformer mean by at least 0.05 on both test and held-out topology partitions. Its mean end-to-end time must be at most 1.25 times that of the strongest deterministic recall baseline on each. Five percentage points correspond to one more consequential pair per five graphs at this budget. The latency margin limits extra work in a short demo. These engineering thresholds are exploratory. Incomplete evidence is a separate stress test. No tuning on any held-out partition. Failure keeps neural selection experimental and off the default path.

## NO-GO · actual results

Deterministic backup-aware pruning won Recall@4 on both complete partitions. The transformer missed an average 1.125 top-four pairs per test graph and 1.167 per regional graph. It was slower than pruning on both. The MLP achieved higher NDCG on all three partitions. Neither neural model justifies replacing the deterministic path.

Recall counts membership in the exact top four. NDCG divides the sum of impact at rank i divided by log2(i+1) by its ideal value. Recovery divides the selected impact sum by the ideal sum. Best is the largest verified impact among four simulations. Regret subtracts that value from the exhaustive maximum. Metrics are averaged across three seeds within each graph for learned methods, then equally across graphs. SD is population variation across graph means. The [raw benchmark](../research/oracle/results/benchmark.json) includes dispersion, selected indices per seed, ground truth and uncertainty. Indices address lexicographically sorted pairs within the generated graph.

Random uses the graph seed. Enumeration follows the existing stable candidate ordering without applying minimality pruning. Reach adds service reach counts. Union weights distinct reachable services. Pruning discounts services retaining a structurally untouched alternative. MLP and GFSRT see identical node and pair inputs. All structural methods pay the same common extraction pass including heuristic summaries. The neural tensors omit heuristic scores. Every method then re-simulates four pairs on the same graph and checks outputs against exhaustive labels.

Timings cover candidate preparation, scoring, sorting, engine initialization and four exact simulations, excluding offline ground truth, model load, HTTP and Aegis. Learned models were resident. Score time includes tensor packing. Heuristic scoring occurs during extraction. Zero in score time for random and enumeration means no separately timed stage. Total time includes that work.

### Test

| Strategy | Recall@4 ± SD | NDCG@4 | Recovery | Misses | Best | Regret | Features ms | Score ms | Exact ms | Total ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| random | 0.109 ± 0.176 | 0.445 | 0.447 | 3.562 | 24.938 | 10.750 | 0.000 | 0.000 | 3.854 | 3.908 |
| enumeration | 0.344 ± 0.121 | 0.701 | 0.661 | 2.625 | 35.688 | 0.000 | 0.000 | 0.000 | 3.980 | 4.004 |
| reach | 0.531 ± 0.214 | 0.906 | 0.927 | 1.875 | 34.938 | 0.750 | 0.494 | 0.000 | 4.118 | 4.621 |
| union | 0.766 ± 0.242 | 0.958 | 0.951 | 0.938 | 35.688 | 0.000 | 0.453 | 0.000 | 4.240 | 4.702 |
| pruning | 1.000 ± 0.000 | 1.000 | 1.000 | 0.000 | 35.688 | 0.000 | 0.461 | 0.000 | 4.455 | 4.924 |
| mlp | 0.682 ± 0.185 | 0.985 | 0.981 | 1.271 | 35.688 | 0.000 | 0.470 | 0.547 | 5.340 | 6.369 |
| gfsrt | 0.719 ± 0.150 | 0.971 | 0.972 | 1.125 | 35.688 | 0.000 | 0.465 | 0.808 | 4.685 | 5.969 |

### Regional

| Strategy | Recall@4 ± SD | NDCG@4 | Recovery | Misses | Best | Regret | Features ms | Score ms | Exact ms | Total ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| random | 0.042 ± 0.093 | 0.366 | 0.384 | 3.833 | 15.583 | 19.750 | 0.000 | 0.000 | 3.411 | 3.462 |
| enumeration | 0.625 ± 0.239 | 0.881 | 0.868 | 1.500 | 35.333 | 0.000 | 0.000 | 0.000 | 3.887 | 3.911 |
| reach | 0.479 ± 0.216 | 0.886 | 0.907 | 2.083 | 35.333 | 0.000 | 0.457 | 0.000 | 3.804 | 4.271 |
| union | 0.896 ± 0.160 | 0.987 | 0.981 | 0.417 | 35.333 | 0.000 | 0.452 | 0.000 | 3.835 | 4.297 |
| pruning | 1.000 ± 0.000 | 1.000 | 1.000 | 0.000 | 35.333 | 0.000 | 0.453 | 0.000 | 4.392 | 4.856 |
| mlp | 0.604 ± 0.264 | 0.990 | 0.986 | 1.583 | 35.333 | 0.000 | 0.458 | 0.507 | 3.983 | 4.961 |
| gfsrt | 0.708 ± 0.125 | 0.981 | 0.976 | 1.167 | 35.333 | 0.000 | 0.458 | 0.764 | 5.345 | 6.580 |

### Incomplete

| Strategy | Recall@4 ± SD | NDCG@4 | Recovery | Misses | Best | Regret | Features ms | Score ms | Exact ms | Total ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| random | 0.062 ± 0.108 | 0.392 | 0.397 | 3.750 | 20.583 | 10.250 | 0.000 | 0.000 | 6.448 | 6.499 |
| enumeration | 0.146 ± 0.160 | 0.420 | 0.429 | 3.417 | 24.833 | 6.000 | 0.000 | 0.000 | 3.931 | 3.954 |
| reach | 0.167 ± 0.186 | 0.599 | 0.600 | 3.333 | 25.500 | 5.333 | 0.472 | 0.000 | 3.990 | 4.470 |
| union | 0.229 ± 0.297 | 0.575 | 0.613 | 3.083 | 26.417 | 4.417 | 0.460 | 0.000 | 4.613 | 5.082 |
| pruning | 0.396 ± 0.330 | 0.640 | 0.693 | 2.417 | 28.333 | 2.500 | 0.452 | 0.000 | 3.906 | 4.367 |
| mlp | 0.326 ± 0.142 | 0.703 | 0.731 | 2.694 | 28.417 | 2.417 | 0.450 | 0.498 | 4.125 | 5.087 |
| gfsrt | 0.250 ± 0.156 | 0.578 | 0.599 | 3.000 | 26.278 | 4.556 | 0.456 | 0.759 | 4.428 | 5.654 |

## Interpretation

The complete synthetic graphs have simple acyclic dependency paths with ready alternatives. Pruning nearly reconstructs the simulator's rule in this restricted setting. Both learned models and pruning found at least one maximum-impact pair on every complete evaluation graph. Stable ID ties matter. Seven of 16 test graphs and eight of 12 regional graphs tied across the fourth-place cutoff. Even lexicographic enumeration recovered the maximum because region IDs sort early and hosting concentration dominates this generator. This limits evidence for sophisticated prioritization.

Unknown paths expose a much harder problem. On incomplete graphs the transformer missed three top-four pairs on average. Seed 73 missed the maximum on graph 44601. ML learned synthetic simulator behavior and cannot restore missing provider evidence. The simpler MLP recovered more aggregate impact on that split than pruning, but did not improve the primary complete-graph criterion.

A separate exhaustive replay averaged 15.58 ms per test graph, 16.96 ms regional and 13.55 ms incomplete including graph engine initialization and pair generation. Bounded search saves simulations, yet exhaustive evaluation is practical at this scale. No production throughput, probability forecast, causal validation, statistical superiority or global optimality outside the enumerated corpus follows.
