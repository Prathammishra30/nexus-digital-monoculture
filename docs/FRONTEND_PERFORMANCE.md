# Frontend measurements

Local Windows Chrome, production Next, FastAPI on loopback, no CPU/network throttling, 1920 × 1080 synthetic graph with 90 nodes and 112 edges. Use `signals.spec.ts` with the [browser setup](BROWSER_VERIFICATION.md). These are single-run observations sampled before or during interaction, without field data.

| Measurement | Observed |
|---|---:|
| First contentful paint | 56 ms |
| Last buffered LCP candidate before interaction | 224 ms |
| Cumulative layout shift observed before interaction | 0.043 |
| Navigation to visible graph and two animation frames | 301 ms |
| Encoded JavaScript response bytes at that point | 274,539 |
| All built static chunk JS, 16 files uncompressed | 903,746 bytes |
| Click to observed active overlay, including Playwright | 47 ms |
| Frame intervals during selection, middle and 35th of 36 | 6.9 / 7.1 ms |
| Selection to inspector, workflow test | 19 ms |
| Simulation HTTP response | 23.69 ms |
| Run to counters / completed highlight | 44 / 1,950 ms |

The sampled LCP and CLS are within the requested local targets. Frame intervals describe browser scheduling, not GPU throughput or guaranteed device FPS. Timing includes test overhead. The canvas is viewport-sized with capped density. The graph is lazy loaded. Short-lived overlays use a bounded signal plan and cancel on unmount. Chart records and fonts are local. New tour sessions reuse an untouched fresh sample for 30 seconds to avoid redundant admission requests. The ten-run heap observations in [browser verification](BROWSER_VERIFICATION.md) are isolated contexts, not a leak test.
