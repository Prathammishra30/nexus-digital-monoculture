# Nexus AI operator guide

Open Nexus AI or press Ctrl/Cmd+K on any of the eleven workspace views. Try “choose Bank 02 UPI then fail it”, “who was affected?”, “now show that one” and “generate a report”. The comparison uses the separate backup fixture. Keep that distinction in a demonstration.

## Execution

The browser asks POST /api/v1/intelligence/chat for typed actions. The backend accepts a session bearer, matching snapshot, recognized page, a selection flag, bounded action history and a coarse result status. The provider sees the question, page, flag, tool names and status. It does not get the snapshot hash, graph, prior prompts, report, file contents or register. Use fictional requests only. The text of a question itself can contain sensitive information.

The provider interface in ai_engine/providers/assistant.py tries Gemini first and Claude second. Selecting automatic fallback can therefore send the same question to both providers. Set only one provider key to restrict that choice. Remote planning is restricted to built-in sample data in LOCAL_DEMO. The existing Cortex investigation pipeline retains its own intent contract and provider configuration. The assistant can call it as a tool. No model training is involved.

The browser resolves names against the active graph. Each action uses a fixed operation. The planner can request another decision after a result, with up to two additional plans and five actions in total. A provider attempt gets four seconds. The browser turn gets thirty seconds. Stop cancels pending browser work and prevents subsequent actions. It cannot undo work already accepted by the backend or downloads. Retry repeats the request against the current workspace.

Results and elapsed times are rendered as the local loop runs. These are browser events, not a server token stream. An action marked “requested” confirms dispatch only. The server never sends model prose to the UI. Session memory retains recent tool outcomes, selected target, clarification and action names in component memory. Changing the session or refreshing clears them. There is no persistent transcript. Offline mode handles a limited vocabulary, common typos, some Hindi-English phrases and selected follow-ups. Unsupported requests may need rephrasing.

## Configuration and security

- Use the locked Python environment and frontend dependencies from the README. Start locally with python scripts/demo.py. The --recording launcher explicitly disables external inference.
- Supply GEMINI_API_KEY and optionally ANTHROPIC_API_KEY through the backend process environment. Keep them out of frontend environment files. NEXUS_PLANNER=offline disables cloud planning. For the new chat route, auto or gemini enables the provider chain. The empty .env.example lists names only. Omit unused variables so empty values do not override application defaults.
- Set NEXUS_GEMINI_MODEL and NEXUS_CLAUDE_MODEL to override the defaults gemini-3.6-flash and claude-haiku-5-5. See the [Gemini model list](https://ai.google.dev/gemini-api/docs/models), [generateContent reference](https://ai.google.dev/api/generate-content), [Claude models](https://platform.claude.com/docs/en/about-claude/models/overview) and [Messages reference](https://platform.claude.com/docs/en/api/messages/create). Account access is unverified.
- Run python -m scripts.agent_smoke with the backend key available for one live Gemini request using a synthetic question. The script prints only the verdict. It exits 2 if credentials are missing. It calls Gemini directly so a fallback cannot masquerade as success.
- In PUBLIC_DEMO, staging and production, protected routers require a verified OIDC login with investigation:read. A trusted same-origin login proxy must strip inbound X-Nexus-Identity and inject the logged-in user's signed OIDC token. The ordinary Authorization bearer still scopes the workspace. Configure the existing issuer, audience and JWKS settings and protect direct backend access. No standalone login UI or deployed proxy was provisioned. Missing identity or verification infrastructure denies access. Use TLS. The local demo is for loopback only.
- Chat accepts up to 18 requests per session per minute. Existing admission control also bounds requests by peer, operation and process. These are process-local limits. Size the deployment and configure shared gateway limits separately.
- The model cannot propose source edits, arbitrary commands, arbitrary URLs, session deletion or replacement. Direct local requests for sample replacement or ending a session require confirmation. The separate development review server still requires its own private code and approval for a single predefined documentation patch. Never run it in deployment.
- Run python -m scripts.check_history after a production build. It checks all locally reachable Git revisions and built Next.js files including binary files, excluding cache and lock files. CI runs full-history scanning on a full-depth checkout and a separate generated-file scan after the frontend build. Exact historic test and placeholder matches are excluded. Pattern scanning cannot prove the absence of secrets.

## Page actions and tools

“Manual” means the assistant has no corresponding executable tool. “Partial” identifies a narrower action or a necessary handoff. These are capability mappings, not test verdicts. The UI retains its existing page names.

| Page | Action | Tool or example | Coverage |
|---|---|---|---|
| All workspace pages | Navigate by view or alias | open Dashboard, open Graph Explorer, open Discovery, open AI Assistant | Available |
| All | Theme, shortcut, next suggestions, retry, stop | toggle theme, Nexus AI launcher, Stop and Retry | Available |
| All | Collapse sidebar, notification drawer, mobile drawer, skip links, browser history | User controls | Manual |
| All | Guided tour start, speed, Next, Back, reset and exit | User controls | Manual |
| All | Inspect named evidence disclosure | disclose via expand followed by a unique heading | Partial, native details on current page |
| Dashboard / Overview | Pick bank and service, trace dependency | bank via choose Bank 02 UPI, then trace dependency | Available |
| Dashboard | Top providers and view all | highlight biggest vendor, risk summary | Available |
| Dashboard | Personal review list reorder, remove and undo | User controls | Manual |
| Graph Explorer / Synapse | Search, node type, select and inspect | search nodes Bank 02, filter by banks, highlight Shared TSP C | Available |
| Synapse | Follow graph paths and inspect adjacent nodes | highlight an exact node, focus neighborhood | Partial, no arbitrary edge click |
| Synapse | Zoom, fit, gestures, scrolling and reset | zoom in, zoom out, fit graph, gestures, resume scrolling, reset view | Available |
| Synapse | Drag, hover tooltip, native fullscreen | User gestures | Manual |
| Synapse / Kill Switch | Target, duration, simulate | fail it for 6 hours, fail biggest vendor | Available, one target |
| Kill Switch | Pause, resume, replay, reset run | pause, resume, replay | Partial, reset stays manual |
| Kill Switch | Paths, report and mitigation | expand Failure paths, open report, compare backup | Available |
| Mitigation | Run comparison, inspect fixture, replay | compare backup, fixture node followed by a label, replay recovery | Available |
| Mitigation | Report options | report options, backup fixture | Available |
| Risk Analysis | Concentration and exposure, inspect a named provider, explore pairs | summary, disclose, highlight, explore failure pairs | Partial, no arbitrary chart-point clicks |
| Discovery / Data Sources | Analyze repository | analyze repo, then choose package.json up to 64 KiB | Partial, local direct dependency counts only. No cloning, transitive discovery or vulnerability analysis |
| Data Sources | Choose, drop and apply a synthetic register | upload register opens Data Sources | Partial, manual file selection and apply |
| Data Sources | Replace with sample, download sample | load synthetic sample, download sample CSV | Available, replacement requires approval |
| Data Sources | Provider search, filter, sort and trace | search providers shared, provider type sub-vendor, sort providers by impact or links or name, highlight | Available |
| Data Sources | Graph JSON and terminate session | export graph, end session | Available, revocation requires approval |
| Reports | Select outage or comparison | register outage, backup fixture | Available |
| Reports | Export HTML and JSON | generate a report, export JSON report | Partial, agent exports the active register simulation. Use the page for comparison downloads |
| Reports | Print or save to PDF | Native print dialog | Manual |
| AI Assistant / Cortex | Select investigation presets | largest exposure, provider resilience, failure pairs, RBI references, shared TSP outage | Available as local controls |
| Cortex / Aegis | Run question, inspect evidence, return | investigate largest exposure, inspect evidence, open Cortex | Available |
| Mirror | Trigger isolated scenario and inspect AI component | test provider failure, test verifier failure, test telemetry failure, test oracle unavailable, AI component followed by its label | Available |
| Oracle | Split and best epoch | benchmark split followed by a label, best epoch | Available |
| Oracle | Method buttons and epoch scrubbing | Research controls | Manual |
| Nexus AI | Search project metadata, health, diagnostic cards | explain the graph, what is broken | Partial, indexed symbols and graph checks only |
| Nexus AI | Edit files or run commands | No general tool | Disabled. Separate development review only |
| Policy and error pages | External links, legal text, recovery, reconnect | User controls | Manual |

## Local verification record

The standard Python, frontend unit, review, lint, typecheck, production build, architecture and Chrome browser suites ran after each stage. Counts below are per stage, without summing repeated runs.

| Stage | Python | Frontend units | Review | Chrome core + submission |
|---|---:|---:|---:|---:|
| Chat | 276 | 10 | 3 | 12 + 4 |
| Tools | 276 | 12 | 3 | 12 + 4 |
| Loop | 276 | 13 | 3 | 12 + 5 |
| Live UI | 278 | 13 | 3 | 12 + 7 |
| Final coverage and log redaction | 279 | 14 | 3 | 12 + 8 |

PASS on the final checks above. Two extra browser cases initially timed out on confirmation dismissal and the timing of a new prompt. The final eight submission cases passed on replay after explicit confirmation handling and a receipt assertion. Additional Chrome runs passed four control, three enterprise interaction and one privacy case. Both Docker-free launcher checks returned HTTP 200 on both services. The local OIDC issuer, mocked provider HTTP responses, browser replan fixture and offline workflows were exercised separately.

NOT TESTED against live Gemini or Claude, a deployed login proxy or a real banking register. The Gemini smoke script exited before making a request because no backend key was configured. Firefox, WebKit, exhaustive hardware checks, the timed recording and the complete optional visual matrix were not rerun on this branch.
