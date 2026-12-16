# Oracle · pair investigation

The research question is whether a graph-aware transformer can select consequential simultaneous failures better than deterministic strategies under a fixed exact budget. The [benchmark](ORACLE_EVALUATION.md) yielded a no-go for neural deployment. Public requests use only the deterministic strategy.

## Workflow

Use a Phase 3 bearer session. GET /api/v1/oracle/status, /api/v1/oracle/model-card and /api/v1/oracle/benchmarks expose policy, training history and recorded results. POST /api/v1/oracle/rank with {} to get a shortlist without impact claims. POST /api/v1/oracle/investigate with {} or ask Cortex "Find consequential combinations of dependency failures within a fixed investigation budget." The result contains findings.oracle and structured claims. Candidate counts and limits describe the search. A normal Cortex report retains its own offline mode separately from the ranking strategy.

1. The server binds oracle:rank, investigation:read and gateway permissions. Aegis permits only a scoped graph read for the ranking worker. The planner cannot override the strategy or budget.
2. Enumerate unordered pairs from vendor, sub-vendor, region and cloud provider identifiers. Reject above 24 candidate nodes, 400 total nodes or 600 edges. At most 276 pairs can be ranked. On at most four pairs use EXACT_ENUMERATION. Larger supported graphs use HEURISTIC_RANKING.
3. The deterministic score sums criticalities over the union of structurally dependent services, discounting a service when a declared alternative route avoids both failed nodes. This simplifies grouped readiness and incomplete evidence. Only pair order is consumed. The Phase 2 minimal-set algorithm prunes supersets of known cuts for one service. That would drop consequential pairs in a systemic impact search. We reuse its stable combination order as a control and test separate survivor-based pruning.
4. For each of up to four selected pairs, the risk tool simulates both failures together. Aegis checks the retained simulation, both IDs, immutable snapshot, evidence membership, service ownership, criticality and counts. The best result is the highest verified weighted impact in this subset. At most 13 gateway calls are needed. Exhaustion terminates the investigation. A service can be indeterminate. Unexplored pairs are unassessed.
5. Mirror exposes the encoder, deterministic path, experimental runtime and artifact dependencies. POST /api/v1/mirror/experiments/mirror_oracle_unavailable/run on register-v1 compares the ordinary deterministic path with a controlled missing artifact and verifies the outputs of both legs. This experiment does not simulate a live provider incident.

## Optional path

Only the explicit local research demonstration enables ORACLE_NEURAL for a built-in synthetic graph. It uses CPU evaluation and inference mode. Trusted registry identifiers restrict file selection. Check size, symlinks, digest, schema, tensor dimensions and finite values before using scores. Missing dependencies, invalid weights and a cooperative two-second load/inference deadline select ORACLE_FALLBACK. The timeout cannot preempt a running native operation. The ordinary API has no neural switch, training job, path or checkpoint upload.

## Cost

For N candidates and V nodes, E edges, structural preprocessing traverses forward and reverse adjacency per candidate. Storage for reachability is O(NV). The pair pass scans reachable nodes and service alternatives, bounded by O(N²(V+E)). Sorting P pairs costs O(P log P). Attention is quadratic in candidate count at fixed width. One encoding serves all pairs per graph. Generation and ranking are bounded even for disconnected components. Model scores are internal priorities only.
