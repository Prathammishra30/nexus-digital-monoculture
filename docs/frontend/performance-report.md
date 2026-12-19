# Production build measurements

Windows, local Chrome, synthetic sample, offline engine, Next webpack builds, loopback API. Individual observations from d4bc9d7 and a910db7, before the vendor index was moved above the preview. Concurrent verification jobs and server startup introduce variance. See [lab output](../../artifacts/phase-5e/performance/chrome.txt). The final rerun is listed separately. Values in milliseconds unless marked.

|Measurement|Before|Redesign|
|---|---:|---:|
|First contentful paint|64|68|
|Largest contentful paint sampled by graph readiness|244|252|
|Cumulative layout shift sampled at same point|0.04475|0.04772|
|Graph with 90 nodes ready plus two frames|326.7|344.5|
|Encoded JavaScript resources in that load, bytes|271111|276418|
|Generated static CSS, bytes on disk|22053|33490|
|Pointer to Ripple active|46|47|
|Frame interval samples|6.9 / 7.0|6.9 / 7.1|
|Workflow navigation load|83.6|116|
|Workflow graph visible|305.1|432.1|
|Workflow JS heap, bytes|12195893|11231002|
|Selection to inspector|22|25|
|Simulation to counters|83|95|
|Complete cascade|1985|2016|
|Maximum observed event duration on navigation|136|144|
|Long tasks on navigation|103, 58|108, 71, 62|

The sampled LCP and CLS meet the requested thresholds. The event sample is a lab diagnostic. Field INP, sustained frame rate, retained heap growth and React commit counts are **unverified**. No conclusion about real institution workloads follows from these samples. Frame sampling covers a short active period. Multiple entries may belong to one interaction.

The new review list, vendor table, focus handling and animation styles increase payload, especially CSS. Graph readiness varied across runs. Profile again on a slower target laptop before approving performance. Keep the existing dynamic graph import, local fonts, keyed rows and bounded sample. Counters and reorder transitions stop on completion, drag autoscroll runs only while held. No new packages or always-running animation loop.

Reproduce with signals.spec.ts and workflow.spec.ts. For the extra navigation measurement, copy [probe](../../artifacts/phase-5e/performance-probe.ts.txt) into a disposable frontend/tests/measure.spec.ts **after** building, run Playwright against the production servers, then keep the probe outside the TypeScript build. It is lab instrumentation only.

The [final Chrome sample](../../artifacts/phase-5e/performance/final.txt) at e41ceb9 reported LCP 316 ms, CLS 0.04772, graph readiness 517.1 ms, JS 276421 bytes, heap 12932620 bytes and a 2003 ms cascade. CSS remained 33490 bytes. Graph readiness was slower than baseline in both samples. WebKit frame samples of 22 and 32 ms also warrant profiling. These results do not establish steady 60 fps.
