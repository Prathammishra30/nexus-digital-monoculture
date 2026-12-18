# Phase 5B.4 · local release evidence

18 December 2026. Base ca6dfc1361bdc44bb8292f9cc70224bd131f766f, branch feat/phase-5b4-premium-observatory. No unrelated backend, deployment, model training or score changes. See the linked PR and repository check history for the immutable integration record.

## Review

- [Design system and verified sources](DESIGN_SYSTEM.md), [initial findings and 50-item ledger](FRONTEND_PREMIUM_AUDIT.md), [Impeccable review](IMPECCABLE_DESIGN_AUDIT.md), [Vercel review](VERCEL_UI_AUDIT.md).
- [Architecture](FRONTEND_ARCHITECTURE.md), [Ripple](RIPPLE_INTERACTION_ARCHITECTURE.md), [responsive behavior](RESPONSIVE_DESIGN.md), [accessibility](ACCESSIBILITY_AUDIT.md), [security](FRONTEND_SECURITY.md).
- [Screenshots, browser tests and rehearsals](BROWSER_VERIFICATION.md), [performance](FRONTEND_PERFORMANCE.md), [recording guide](RECORDING_GUIDE.md), [script](DEMO_SCRIPT.md).

## Checks

Commands in the Python rows ran in .venv-phase4 unless otherwise specified, frontend commands in frontend. PASS rows below returned exit 0. Browser variables and run selection are in the browser record.

| Command | Outcome |
|---|---|
| python -m compileall -q backend nexus_domain discovery_engine ai_engine risk_engine graph tests scripts | PASS |
| python scripts/validation/validate_architecture.py | PASS |
| python -m pytest -q | PASS 236, one optional skip, one NetworkX directed graph hash warning |
| .venv-oracle/Scripts/python.exe -m pytest -q | PASS 240, one warning |
| python -m scripts.gateway_smoke | PASS |
| python -m ai_engine.evaluation.cortex_cases | PASS nine recorded cases, no live model |
| python -m ai_engine.evaluation.mirror_cases | PASS controlled trials, no live provider |
| Oracle registry check with neural Python | PASS six SHA-256 comparisons and checkpoint loads, 136 graphs and 5,129 pairs. Experimental NO-GO retained |
| npm test | PASS nine unit and component tests |
| npm run lint, npm run typecheck, npm run build | PASS each |
| npm run e2e with AXE=1 and capture | PASS 12, including 11-view desktop accessibility, width matrix, touch contact, pan and zoom geometry, cancellation, evidence and exports |
| npm run e2e -- observatory.spec.ts -g guided | PASS ten quick tours, separate paced, mobile axe and video runs |
| npm run e2e -- observatory.spec.ts with Firefox and REHEARSE=quick | PASS three |
| python scripts/demo.py --recording --check --frontend-port 3286 --backend-port 8286 | PASS fresh staged-source export, npm offline mode after installation |
| python scripts/demo.py --check --frontend-port 3287 --backend-port 8287 | PASS same export, no Docker |
| Local Playwright restart probe against the production export | PASS localhost and 127.0.0.1, observed backend interruption, restarted same isolated state, successful repeat kill, zero non-loopback browser requests |
| Development shell probe at 127.0.0.1:3000 | PASS session 200 from port 8000 and canvas rendered |
| npm audit | PASS no known vulnerabilities |
| python -m pip_audit -r requirements-phase4a.lock --no-deps --disable-pip and same for requirements-oracle.lock | PASS both, no known vulnerabilities. Audits recommend fully hashed locks |
| python -m detect_secrets scan and git diff --cached --check | PASS prior to commit |
| make demo | NOT RUN GNU Make unavailable on this Windows host. The underlying Python launcher was tested |
| Hardware mobile devices, native zoom UI, WebKit, live Gemini and public deployment | NOT RUN |
| App Router migration and model retraining | NOT APPLICABLE |

The artifact probe iterates ai_engine.oracle.registry.card()['runs'], compares each recorded sha256 with the digest of ROOT / (name + '.safetensors'), loads each named checkpoint and reads the saved manifest and benchmark eligibility. No retraining.

## Failures corrected and residual limits

First lint failed on the config process global. Explicit Node import resolved it. Initial graph runs failed on undefined straight-edge controls and old single-graph test selectors. New navigation and mobile tests initially used the wrong viewport scope, ambiguous selectors and the Next route announcer. Corrected the tests and reran. The [browser record](BROWSER_VERIFICATION.md) describes throttling and video corrections. These earlier failed checks returned 1. Playwright printed a Node terminal-color environment warning. npm ci warned about the existing ESLint 9 lifecycle.

The local synthetic demo is the release target. External access would require the controls in the security review. No claim of production banking readiness, WCAG certification or regulatory compliance.
