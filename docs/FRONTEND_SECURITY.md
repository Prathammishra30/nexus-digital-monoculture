# Phase 5B.4 browser security

Use fictional data exclusively. The demo has no bank identity proof, SSO, durable tenant isolation, managed deletion, production monitoring or independent security certification. Keep LOCAL_DEMO bound to loopback. PUBLIC_DEMO must be sample-only. No public deployment was performed.

| Boundary | Controls and residual risk |
| --- | --- |
| Session | In-memory bearer per browser workspace. No credential or register persistence in localStorage, cookies, URLs or analytics. A new page obtains its own session. An XSS or compromised browser can still read active data. Expiration and gateway scope checks remain essential |
| Origins | Explicit backend CORS origins, omitted ambient credentials, no cookie authentication. CORS wraps the gateway so early size and rate rejections are readable by allowed origins. Preflight does not authorize the operation. Non-browser clients can still issue requests. Revisit CSRF if cookie authentication is added |
| Uploads | The public gateway denies dataset writes. The local UI checks non-empty CSV/JSON files up to 64 KiB. Server validation enforces body, rows, fields and graph budgets. Extension checks alone cannot establish safety. Failed uploads cannot replace a loaded workspace |
| Rendering | Untrusted text uses React escaping and canvas labels. No executable Markdown, arbitrary navigation from records or raw HTML injection. Only official HTTPS RBI links matching the configured host pattern are clickable. Framing is denied, MIME sniffing disabled and referrer information suppressed |
| Export | The only CSV download is the fixed repository sample. No arbitrary register-to-spreadsheet export. Server-generated HTML escapes values and downloads as a file. JSON and HTML exports may persist on disk. Protect or discard them locally |
| Requests | Static endpoint paths, encoded IDs, no retry on mutations, short timeouts and cancellation. The server enforces permissions, graph bounds, session quotas and snapshot consistency. Abandoned work may consume quotas |
| AI and research | Controlled IDs and fixed experiment bodies only. Synthetic test adapters cannot take down a real provider. The frontend offers no tool executor, provider key field, training operation or weight upload. File presence does not validate checkpoint integrity or enable neural inference |

The guide, shell and Playwright suite work with the default offline planner. External planning requires deliberate server configuration. Keep it disabled in confidential or offline rehearsals. The UI only presents recorded action summaries. Console assertions allow expected failures in explicit negative tests. Captures use synthetic snapshots. Never retain browser traces, headers or screenshots of sensitive data in the repository.

Before any real deployment review the threat model, restrict network exposure, add authenticated user and tenant boundaries, enforce TLS, design a CSP for the deployed Next.js runtime, review data retention and incident response, and test independent rate limiting. An error boundary, local secret scan and dependency audits cannot establish banking security.
## Review scope

The development rewrite sends only /api/v1 paths to the fixed loopback gateway. Production expects an explicit public API base at build time or a trusted same-origin gateway. Set CORS to precise frontend origins. Robots metadata reduces indexing and offers no access control. The drawer, shortcut handler and hash reader do not grant permissions.

The only added direct package is the development-only Playwright axe integration. The test context uses synthetic input. Keep generated video, logs and credentials out of source control. See [checks](PHASE_5B4_VERIFICATION.md).
