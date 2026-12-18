# Browser verification · 18 December 2026

Production Next and Uvicorn on Windows, isolated gateway state directories, Chrome through Playwright 1.66.0. A separate Firefox 162 pass covered history, invalid routes, reflow, drawer and the guided workflow. All successful scenarios used the real backend. The explicit error tests also inject aborted transport, malformed responses and a missing artifact.

## Repeat locally

Install the Python lock and run npm ci per the README. In frontend set NEXT_PUBLIC_API_URL=http://127.0.0.1:8185/api/v1 **before building**. Set PW_CHANNEL=chrome for installed Chrome and NEXUS_PYTHON to the Python command relative to the repository root. Use an isolated NEXUS_STATE_DIR per server launch. Run `npm run build` then `npm run e2e`. The suite serves 3185 and 8185. Do not run other clients against the test gateway. Keep one worker and a fresh state directory.

| Extra environment | Playwright command after npm run e2e -- |
|---|---|
| AXE=1 | observatory.spec.ts |
| REHEARSE=quick, TOURS=10 | observatory.spec.ts -g guided |
| REHEARSE=paced | observatory.spec.ts -g guided |
| REHEARSE=mobile, AXE=1 | observatory.spec.ts -g guided |
| REHEARSE=video | observatory.spec.ts -g guided |
| PW_BROWSER=firefox, REHEARSE=quick | observatory.spec.ts |

Set each row independently. Install Firefox with the project's Playwright binary. For synthetic captures set NEXUS_CAPTURE=1 and NEXUS_CAPTURE_DIR=../.nexus/after. The isolated capture directory also holds the 404. The matrix writes to ../.nexus/mobile. Save the WebM outside test-results before the next launch.

## Reliability

The first batch passed eight tours and throttled two. The full suite separately encountered HTTP 429. Demo Mode was creating a second session immediately after a fresh boot. Reusing the untouched sample removed nine requests per fresh run. The original 240-request rolling minute and all authorization rules remain in force. The full suite then passed 12/12 and the ten-tour run used 201 logged gateway requests including readiness.

Independent browser contexts, first cold session then warm server. Each successful tour asserted the headline, selected dependency, exact 12/12/12/60/38 result, final bank count, proposed route, after impact, offline investigation, evidence registry, controlled fallback and report. No observed unexpected browser errors, failed network requests, incorrect tested highlights, duplicate kill submissions or session bleed. The regular workflow also checks exact edge and institution ID sets. Visual review was sampled, not frame-by-frame across every tour.

| Run | Elapsed ms | Initial / final JS heap bytes |
|---|---:|---:|
| 1 | 3283 | 11390290 / 20336544 |
| 2 | 3134 | 11290790 / 21475782 |
| 3 | 3284 | 11457290 / 21389461 |
| 4 | 3280 | 11263806 / 20703257 |
| 5 | 3109 | 10846279 / 20952295 |
| 6 | 3211 | 12348671 / 21581304 |
| 7 | 4202 | 11407434 / 20964302 |
| 8 | 3448 | 11014622 / 20437000 |
| 9 | 3586 | 11555554 / 21647186 |
| 10 | 3320 | 11435014 / 20722246 |

Separately the automated presenter-paced script took 150.024 s including scheduled holds. No live presenter was timed. The video run took 23.986 s including overview selection, propagation, recovery, Mirror and a mobile drawer transition. Frames were sampled from the real WebM. Video capture initially failed because Playwright requires worker video settings at file scope. A subsequent recording was stopped when switching scenario manually left the guide. The corrected recording selects a dependency before entering the guided run.

## Visual evidence

Reviewed [baseline views](screenshots/5b4/before.png), [final desktop sheet](screenshots/5b4/after.png), [mobile sheet](screenshots/5b4/mobile.png), [overview](screenshots/5b4/overview.png), [selection](screenshots/5b4/synapse.png), [impact](screenshots/5b4/kill-switch.png), [mitigation](screenshots/5b4/mitigation.png), [phone impact](screenshots/5b4/mobile-impact.png) and [print media](screenshots/5b4/report-print.png). Full local sets are under .nexus/before, .nexus/after and .nexus/mobile. The ignored .nexus/observatory.webm is deliberately local. Narrow and very large networks may need zoom or text inspection. See [responsive](RESPONSIVE_DESIGN.md) and [accessibility](ACCESSIBILITY_AUDIT.md) limits.
