# SYNTHETIC pair corpus

The 136 generated graphs contain 17–45 nodes and 6–12 candidate dependencies. Every unordered pair was simulated, 5,129 of 5,129 possible. Initial generation took 2.93 seconds. Each graph has 4–10 fictional institutions, one to three services per institution, 4–7 vendors, 0–2 upstream providers and 2–3 regions. Criticalities span 1–5. All topology and readiness choices are synthetic assumptions. No third-party scans or personal data are involved.

| Partition | Graphs | Exact pairs | Purpose |
| --- | ---: | ---: | --- |
| Training | 80 | 2,923 | Fit parameters |
| Validation | 16 | 564 | Early stop and choose checkpoint |
| Test | 16 | 646 | Same family mix, new graphs |
| Regional | 12 | 564 | Held-out concentration policy |
| Incomplete | 12 | 432 | Unknown hosting semantics |

Each split starts at seed 4600 plus 10000 times its zero-based split index. Hub, distributed, redundant and shared upstream policies rotate within ordinary splits. Different provider routes can converge on the same hosting region. The held-out policy concentrates routes into one region with two upstream providers. It tests a changed generation distribution, not a guarantee of previously unseen substructures. Incomplete graphs are independently generated. No paired perturbation of a training graph appears in evaluation.

The [manifest](../research/oracle/results/manifest.json) records seeds, family, snapshot identity, wiring fingerprints, exact candidate counts, label digests and simulator revision. Cached labels are regenerated locally. Each record identifies the failed pair, unavailable-service weighted impact, affected institutions, critical services down and indeterminate count. Uncertain services never contribute confirmed impact. The complete partitions assert zero indeterminate labels. Of 432 incomplete scenarios, 363 contained indeterminate outcomes.

## Leakage controls

Splits share neither seed, snapshot nor wiring fingerprint. A second check groups directed graphs by five-round Weisfeiler-Lehman hashes using only node kinds. No group crossed partitions. These checks do not rule out all statistical similarity. Generation uses no real identifiers. No preprocessing is fitted across graphs. Each candidate contributes type, normalized in/out degrees, reachable service fraction, reachable criticality fraction, alternative share, downstream dependency count, unknown-evidence flag and critical-service fraction. Pair features measure common service fraction, common criticality, upstream intersection, ancestor relation and union alternative share. No simulation outputs, baseline scores, IDs, graph seeds or family labels enter the input tensors. The graph's declared criticalities and reachability can be strongly predictive by construction.
