# Synthetic demo security limits

Use only fictional records. A scoped expiring bearer proves possession of a demo session. There is no account authentication, bank identity, durable tenant identity, key management or certification.

- Keep LOCAL_DEMO on loopback. PUBLIC_DEMO denies arbitrary uploads and exposes server-controlled synthetic fixtures. Only the repository-owned sample is downloadable CSV. User content is never exported as spreadsheet formulas. HTML reports escape untrusted values.
- Use one worker, local disk and a private state directory outside web roots. SQLite stores synthetic records in plaintext. The default mode-specific databases, WAL and shared memory files are ignored by Git. Protect filesystem access. Avoid backing up transient sessions. Restoring a previous copy can reintroduce revoked sessions until expiry.
- The API uses explicit CORS origins, authorization headers and no ambient authentication cookies. Cookie changes would require a new CSRF assessment. Require TLS and upstream rate controls before any exposed service. Request windows are process-local and reset on restart. A malicious client can exhaust anonymous session capacity. This is unsuitable for internet-scale or real financial data.
- The server validates scoped tool permissions and limits exact engine work. It cannot forcibly stop arbitrary Python threads. The HTTP deadline is a cooperative guard. Never add shell tools or arbitrary URL fetchers. Keep the optional cloud planner disabled during offline operation.
- Prompt and credential fields are excluded from the synthetic ledger. Structured logs omit bodies and user-supplied paths. Filters are defense in depth. Review host, proxy and provider logs separately. Never type secrets into the demo.

Review references include the [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) for authorization, resource consumption and configuration, and [OWASP prompt injection guidance](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) for untrusted input and restricted tools. These checks are a scoped engineering review. They cannot establish regulatory compliance.
