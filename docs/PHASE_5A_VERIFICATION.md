# Phase 5A verification · 17 December 2026

## Starting point and scope

Fetched origin and checked the clean Phase 4C branch against its remote counterpart at git:e5c82ae8d3a3464c1abf1571bce1d475e215ec9f. Work is on `feat/phase-5a-observatory`. The baseline suites passed before implementation. The application uses the existing simulator and investigation stack. No weights were trained, no provider was contacted for an investigation, and no deployment or merge was attempted.

Windows PowerShell, Python 3.14.3, Node 25.6.1, npm 11.9.0, Next 16.5.2, Playwright 1.66.0 and installed Chrome. Ordinary Python commands use .venv-phase4 and the research suite uses .venv-oracle. Host Python supplies pip-audit and detect-secrets. Local test servers bind to loopback.

## Command ledger

| Check | Exit | Observation |
| --- | --- | --- |
| Baseline `python -m pytest -q` | 0 | PASS 219 lightweight, one optional skip. Research environment 223 passed |
| Final `python -m pytest -q` | 0 | PASS 222 lightweight, one optional skip. Research environment 226 passed. Suites overlap |
| `python -m compileall -q backend nexus_domain discovery_engine ai_engine risk_engine graph tests scripts` | 0 | PASS |
| `python scripts/validation/validate_architecture.py` | 0 | PASS |
| `python -m scripts.gateway_smoke` | 0 | PASS over loopback including controlled trials and both fixtures |
| `python -m ai_engine.evaluation.cortex_cases` and `python -m ai_engine.evaluation.mirror_cases` | 0 each | PASS offline cases |
| `npm --prefix frontend test` | 0 | PASS six Node unit and static component checks |
| `npm --prefix frontend run lint` and `npm --prefix frontend run typecheck` | 0 each | PASS |
| `npm run build` in frontend | 0 | PASS production build |
| `npm run e2e` in frontend | 0 | PASS eight tests, one worker, 19.1 seconds in the recorded run |
| `python scripts/demo.py --check` | 0 | PASS development launcher, backend /health and frontend / both HTTP 200 without Docker |
| `python -m pip_audit -r requirements-phase4a.lock --no-deps --disable-pip` | 0 | PASS no known vulnerabilities |
| `python -m pip_audit -r requirements-oracle.lock --no-deps --disable-pip` | 0 | PASS no known vulnerabilities |
| `npm --prefix frontend audit` | 0 | PASS no known vulnerabilities |
| `python -m detect_secrets scan` | 0 | PASS no findings in tracked files |
| `git diff --check` and `git diff --cached --check` | 0 | PASS after removing a trailing blank line in the new frontend ignore file |

The Python suites each reported the existing NetworkX directed graph hashing warning. pip-audit recommends distribution hashes for both lockfiles. The CI workflow now runs frontend unit and component tests. Browser execution is local.

## Reproduce the browser check

Install the [root dependencies](../README.md) first. From the repository root use PowerShell with Python on PATH in the activated lightweight environment. If needed set NEXUS_PYTHON to the interpreter path relative to the repository, for example `.venv-phase4\Scripts\python.exe`.

```powershell
Set-Location frontend
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8185/api/v1"
$env:PW_CHANNEL = "chrome"
npm run build
npm run e2e
```

The test runner starts real Uvicorn and Next production servers on ports 8185 and 3185. Use local demo mode with the default offline planner. Alternatively leave PW_CHANNEL unset after installing Playwright Chromium. Set NEXUS_CAPTURE=1 to replace the synthetic PNGs during a run. Unset the test API URL before launching the ordinary demo. The dedicated loopback URL is a test build input.

## Observed workflows

1. The seeded graph contained 90 nodes and 112 edges. The test switched nodes, searched for Shared TSP C, submitted twice in quick succession and observed one simulation. It matched the styled Cytoscape institution IDs and path edge IDs against the actual response. Counters showed **12 affected institutions, 12 services down, 12 critical services down, 60 weighted points and 38 indeterminate services**. Those 38 were individually inspectable. Pause, resume, replay and reset worked.
2. Separate complete-v2 mitigation showed two alternatives sharing a region, a ready independent proposal and **5 → 0** modeled impact. This result does not apply to Shared TSP C. The browser downloaded a synthetic HTML outage report and parsed a JSON backup report for the correct dataset.
3. Offline Cortex returned a completed investigation with limitations. Aegis exposed conditional claims and expandable evidence IDs. Mirror matched the controlled test-provider baseline and deterministic fallback. Verifier failure withheld claims. Telemetry loss showed degraded telemetry. Missing Oracle availability selected fallback.
4. Oracle displayed the recorded experimental NO-GO, disabled neural runtime, 71.9% test and 70.8% regional Recall@4. The deterministic baseline reached 100% on both recorded complete splits. The browser also ran the bounded pair investigation. This phase did not rerun training or derive a new research conclusion.
5. A 1366 × 768 reduced-motion walkthrough reached all nine guide steps, navigated back and reset successfully. Negative tests covered invalid type, size and schema, inert script text, separate tabs, CSV round-trip, unauthenticated reads, unknown scenario, stale snapshot, inaccessible simulation, disconnect, malformed graph response, missing benchmark, navigation and refresh. Only explicit failure and delay tests intercepted requests. No unexpected page or console errors remained. Expected negative-test browser errors included 422, an aborted request and 404.
6. Three added backend tests cover sample round-trip, critical allocations and dataset totals, and allowed versus untrusted origin behavior on early body-size rejection.

## Measurements

One local production browser run with the 90-node fixture, no network throttling and screenshots enabled. These are observations rather than service objectives. Navigation timing reported 93.4 ms to load. The graph was visible at 289.5 ms from navigation start with a Chrome-reported JS heap sample of 12,873,950 bytes. Select to inspector took 22 ms. The simulation request reported 17.8 ms to response end. From submission the counters appeared within 54 ms and the test detected the complete affected set at 1,973 ms. This last time includes illustrative animation and assertion polling. It has no connection to real outage timing.

Summing file lengths under frontend/.next/static after the build yielded 878,486 bytes across 17 JS files, 14,660 CSS bytes and 218,840 WOFF2 bytes. These are raw build totals across chunks, not compressed initial transfer sizes.

## Reviewed 1920 × 1080 captures

[Overview](screenshots/overview.png) · [Synapse](screenshots/synapse.png) · [Kill Switch](screenshots/kill-switch.png) · [Mitigation](screenshots/mitigation.png) · [Alternative paths](screenshots/alternatives.png) · [Cortex](screenshots/cortex.png) · [Aegis](screenshots/aegis.png) · [Mirror](screenshots/mirror.png) · [AI graph](screenshots/ai-graph.png) · [Oracle](screenshots/oracle.png) · [Risk](screenshots/risk.png) · [Reports](screenshots/reports.png) · [Sources](screenshots/sources.png)

## Failures resolved and limits

Early lint and build checks failed on unused imports and an unavailable font entry. Browser checks caught a missing icon, an overly broad alert assertion, a temporary download filename without its CSV extension and a request-limit failure. Preflights had consumed gateway capacity and early errors lacked CORS headers. Allowed-origin CORS now handles preflight and exposes early rejections while the gateway still guards API requests. A backend test initially counted all vendors as direct suppliers. Eight are direct and four upstream. Screenshot review led to repositioned region labels and a shorter replay panel to keep the illustrative caption visible.

**NOT RUN** Live Gemini, real bank data, cross-browser certification, production load tests and cloud deployment. **DEFERRED** Phase 5B recording polish, broader accessibility testing, PDF, live event streaming and production identity controls. The current client renders completed event records and exposes a fixed mitigation demonstration. No arbitrary proposal editor or production banking confidentiality is offered. See [security](FRONTEND_SECURITY.md).
