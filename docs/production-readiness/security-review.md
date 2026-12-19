# Defensive review · loopback only

Used [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/), [Top 10](https://owasp.org/Top10/) and [API risks](https://owasp.org/API-Security/) as review categories. No certification or live attack testing.

|Control|Local evidence|Remaining exposure|
|---|---|---|
|Object and function access|Cross-owner and stale snapshot tests, limited child permissions, server upload prohibition|Bearer theft, host access and absent institution identity|
|Configuration|Fail-closed startup, memory-only public graph, explicit CORS and restricted API target, disabled recording planner|No TLS ingress, production identity, secrets manager, disk encryption or WAF|
|Input, rendering and files|64 KiB bounded stream, duplicate-key rejection, typed records, HTML escaping, hostile UI text test, no arbitrary upload export to spreadsheet|No malware ingestion service. Never open unreviewed files as trusted bank evidence.|
|Browser|Self-only production scripts, frame denial, nosniff, no referrer and disabled sensors. No ambient session cookies. API records use no-store.|Inline styles, browser downloads and development docs require operator care|
|Resource limits|Process 240/min and four concurrent, peer configurable 1–240/min, selected route windows 30/min, session 40 tool calls/min, bounded workers and explicit 429 retry hint|One process, trusted host configuration, adjacent clients may share IP. Preflights can bypass application counters. No distributed control.|
|Injection and AI|Parameterized values, fixed table names, no uploaded instructions as permissions, controlled model failure, no raw prompts in application request events|Optional provider and legacy discovery require outbound enforcement before hosting|
|Evidence and monitoring|UTC identifiers, safe exception bodies, security and business logger tests, isolated recovery|No managed restricted retention or immutable audit proof|

Open bank-use blockers grouped for triage, distinct from scanner CVEs. One critical identity/tenant gap, two high gaps for managed data protection and independently validated infrastructure, two medium gaps for shared resource enforcement and operational alerting, one low maintenance risk for ageing lint tooling. Review changes before reclassifying. No vulnerability-free claim.
