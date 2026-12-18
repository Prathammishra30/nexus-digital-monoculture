# Baseline · 1c51b11 · 19 December 2026

Clean main matched origin. No tracked AGENTS.md. Reviewed README, architecture, API and frontend integration, security, threat model, evidence, Oracle, recovery and verification documentation against the source. Staged-index export with fresh npm ci, synthetic state and offline planner. Two existing locked Python environments.

|Reproduction|Exit|Result|
|---|---:|---|
|python -m pytest -q|0|236 passed, one optional skip, NetworkX hash warning|
|Same with torch|0|240 passed, same warning|
|npm test and npm run build|0 each|9 passed and production build|
|npm run e2e|0|12 Chrome tests. 200 ms LCP candidate, 0.043 CLS, 277 ms graph and 1947 ms replay|

## Boundaries and priorities

The eleven views share a Pages Router React workspace. Inter, Lucide, Cytoscape and the mark are local. Selectors drive bounded FastAPI tools. The synthetic register flows to NetworkX and exact scenario results, scoped HTML/JSON reports and SQLite v1. Uploaded fictional registers use memory. Session tokens stay in tab memory, with digests for synthetic recovery. Cortex uses LangGraph, optional question-only Gemini and deterministic fallback. Aegis verifies claims. Mirror uses controlled faults. Oracle has recorded artifacts and disabled experimental neural ranking. No account, commerce, tracker or permission request form was found. Initial code review found no browser persistence API. Verify with a fresh production context.

- Critical for bank use. A session is a bearer capability without institutional identity. Enforce a startup refusal outside supported demos.
- High. No public privacy notices, frontend logout or complete CSP. Demo defaults and legacy development containers are unsafe release defaults. Address notices, deletion, accessible alternatives and browser restrictions before the scorecard.
- High. Plaintext transient SQLite, no managed keys, rollback of live credentials unsafe. Use isolated recovery evidence and access restrictions.
- Medium. Single-process request window, sparse audit context, lack of operational alarms. Add resource budgets, redacted structured events and local probes.
- Low. Reflow and assistive technology coverage incomplete. Test additional widths and policies.
- Informational. CI runs compilation, architecture, Python matrix, frontend and offline workflows. No production rollout is authorized.
