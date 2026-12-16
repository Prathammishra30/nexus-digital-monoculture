# Demo trust boundary

LOCAL_DEMO is for loopback only. Legacy routes remain outside gateway session controls. PUBLIC_DEMO removes legacy routes and dataset write permission at issuance. Neither mode authenticates a person. Anyone can open a sample session. PRIVATE_AUTHENTICATED and unknown modes fail startup. Never submit confidential data.

Keep opaque bearer tokens in memory. Sessions expire after 900 seconds and are pruned during issuance. At most 32 coexist. Object lookup searches only the current session. Shared public sample evidence is intentionally identical. HTTP errors include 401 for missing or expired credentials, 403 for insufficient scope, 404 for missing objects, 409 for stale context, 413 for oversized bodies, 415 for unsupported uploads, 422 for invalid input and 429 for exhausted budgets.

Process limits are 240 requests/minute, four concurrent requests and ten seconds to response headers. Each session permits 40 tool calls/minute. Compound routes consume multiple calls. The engine budget permits four failures, 400 nodes, 600 edges, 64 candidates and simulations, four paths per service, depth 12 and 1500 ms for bounded searches. Check search completion before interpreting absence. Worker timeouts are cooperative and cannot terminate a Python thread.

Bodies are capped at 65536 bytes, uploads at 80 rows and strings at 80 characters. Text is inert. HTML escapes the payload and disallows scripts. No spreadsheet export is provided. Never paste untrusted fields into formulas. The last 256 tool audit events retain IDs, timing, limits, authorization and status in process memory. No raw request payloads or bearer credentials are recorded there. Disable external access logs containing URLs.
