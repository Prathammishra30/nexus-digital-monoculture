# Local lab

Windows, Core i7-13650HX, 20 logical processors and 24 GiB RAM. Other verification jobs overlapped. TestClient includes routing and serialization, excludes real network and TLS. tracemalloc adds overhead. [Per-route samples](../../artifacts/phase-5c/scripts.benchmark_gateway.txt) contain 12 measurements each for eight operations plus 20 operations across two clients and 50 separate SQLite probes. No measured errors. Throughput 10.88 timed calls/s including setup time, CPU 10.438 s, peak traced Python allocations 37,993,377 bytes. This excludes native and browser allocations. SQLite file total 2,940,928 bytes.

|Operation|Median ms|p95 ms|p99 ms|
|---|---:|---:|---:|
|Single outage|86.37|191.30|191.30|
|Two clients|182.75|230.80|236.19|
|Offline investigation|273.92|690.57|690.57|
|SQLite readiness|0.01|0.02|0.13|

Proposed lab budgets are 500 ms p95 for a single outage to preserve the interactive cascade and 1500 ms for a bounded investigation inside its narration slot. Small nearest-rank tails are often maxima. No field percentile or live model benchmark is implied. The 80-row synthetic boundary generated 400 nodes and 320 edges in 108.2 ms. Zero and 81 rows returned 422.

|Same Chrome probe|5B.4|5C|
|---|---:|---:|
|LCP candidate ms|200|244|
|CLS observation|0.04273|0.04475|
|FCP ms|56|64|
|Graph visible ms|277.3|327.1|
|Observed JS bytes|274539|271111|
|Contact ms|45|46|
|Simulation to counters ms|48|61|
|Complete cascade ms|1947|1964|

The build switched bundlers to enforce the script policy. On this run graph display was ~50 ms later and measured JS was 3428 bytes smaller. The observations fall inside the 2.5 s LCP and 0.1 CLS targets. One sample cannot establish causality or user percentiles. Contact timing is not INP. A field INP value is unavailable.

A repeat of the full Chrome suite after the test-only browser assertions measured 208 ms LCP candidate, 0.04475 CLS, 282.6 ms graph visibility and 1965 ms cascade. The table retains the earlier, slower application-revision result. A separate Chrome event-timing probe over eleven navigation actions with a doubled root font observed 24 event entries meeting the 16 ms duration threshold, with maximum duration 104 ms. This lab observation is not a field INP statistic.
