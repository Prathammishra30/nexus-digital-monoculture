# Single-process rehearsal

Use Python 3.14.3 in a clean virtual environment. Run python -m pip install --upgrade pip then python -m pip install -r requirements-phase4a.lock and npm --prefix frontend ci. Run python scripts/demo.py --check, then make demo or python scripts/demo.py on Windows. For API-only operation use python -m uvicorn backend.app.main:app --host 127.0.0.1 --workers 1 --no-access-log. Probe /health and /ready. Recreate sessions after every restart.

render.yaml is an untested deployment template. Keep automatic deployment disabled. Before any authorized exposure require EXECUTION_MODE=PUBLIC_DEMO, HTTPS at ingress, explicit CORS_ORIGINS as a JSON array of approved origins, body and rate limits at ingress, one replica with one worker and disabled sensitive logging. Validate sample-only behavior and rollback by restoring the previous tested revision and restarting. No persistent state migrates. Do not horizontally scale until sessions, throttles and authorization are coordinated across instances. No AI credentials are needed.

## Security checks before hosting a synthetic demo

Use a single backend process. Keep SQLite, state, logs, backups and keys outside the web root and the repository. Use an encrypted volume with access limited to the service account. Do not accept real customer, employee or banking data. See [the security boundary](../SECURITY.md).

### Frontend and ingress

1. Set `NEXT_PUBLIC_API_URL` at build time to the HTTPS API ending in `/api/v1`, or use `/api/v1` with a same-origin reverse proxy. For Docker, pass this as a build argument. The image default points at the browser's loopback address for rehearsal. Rebuild when the URL changes. Never put credentials in browser settings.
2. Require HTTPS on the frontend and API. Redirect HTTP page requests at the edge. Reject plaintext API requests before accepting tokens or request bodies. Block direct access to origin ports. HSTS takes effect after an HTTPS response.
3. Run the API with `EXECUTION_MODE=PUBLIC_DEMO`, `APP_ENV=demo`, `DEBUG=false`, `GRAPH_BACKEND=memory`, `NEXUS_PLANNER=offline` and no provider keys. Use `CORS_ORIGINS=[]` for same-origin hosting, or supply the exact HTTPS frontend origin in a JSON array. Never expose the local demo or the local review server.
4. Enable `TLS_ENABLED=true` for direct TLS or a server receiving an authenticated proxy's trustworthy HTTPS scheme. With Uvicorn proxy headers, allow only the actual proxy IP addresses and have the edge strip incoming forwarding and identity headers. Do not trust all forwarding sources. With the sample Render template, proxy headers are disabled. TLS enforcement must happen at the ingress or requests will be rejected when the app requires HTTPS. The template alone does not establish this boundary.
5. Set a 64 KiB request limit at ingress, per-client throttles and a managed bot challenge for abusive traffic. The app allows eight public session starts per peer per minute and temporarily blocks identity checks following ten failed bearer validations per peer in a minute. Limits are process-local. Clients sharing one proxy address can share quotas. The Redis configuration check does not integrate the distributed limiter into this request path.

### Access and storage

- Anyone can start a synthetic sample session in public mode. The dataset bearer expires after 15 minutes. Public uploads are denied. AI, Mirror and Oracle require a trusted login proxy that supplies a verified OIDC bearer in `X-Nexus-Identity`. Without it these features are unavailable. Keep institutional routes blocked at the public ingress. Do not grant the browser direct database access.
- No local password or cookie login exists. Configure password storage, MFA, login throttling and bot protection at the identity provider. When an access proxy issues cookies, enforce Secure, HttpOnly, appropriate SameSite and CSRF controls there. Review authentication independently before enabling it.
- For an isolated OIDC rehearsal set issuer, audience, JWKS URI and `AUTH_MODE=oidc`. Mount a separate, randomly generated 32-byte binary file read-only and set `NEXUS_DATA_KEY_FILE` to its absolute path. Keep a recoverable copy under separate key management. A missing or incorrect key prevents opening a populated institutional store. Existing plaintext stores need an operator-controlled offline migration into a fresh encrypted store. Preserve the original and test restore before cutover. There is no automatic conversion or key rotation.
- Institutional snapshot graphs and record contents use AES-256-GCM bound to tenant and resource identifiers. SQLite metadata, audit entries and the separate synthetic demo ledger are outside this encryption layer. Enforce disk and backup encryption. Tenant isolation uses server-side permissions and tenant-scoped SQL. SQLite provides no PostgreSQL-style row policies. Record lists now return metadata. Use the authorized detail endpoint for contents. Reused snapshot and record identifiers return 409.
- Staging and production settings also require the stricter configuration in `backend/app/config.py`. They do not certify a banking deployment.

### Smoke checks at your own boundary

Verify the certificate and HTTP policy from an external test client. Verify that an unapproved browser origin receives no CORS grant, an unauthenticated graph request returns 401, public upload returns 403 with a sample session, and an unrelated session cannot fetch another session's simulation. Check that a sample outage and mitigation work on a phone, that logs contain no credentials, and that the proxy blocks direct identity-header injection. Verify the host, domain, recovery and key-management controls before sharing a public link.

Guidance used for the deployment boundary includes [OWASP REST security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), [OWASP authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Uvicorn proxy settings](https://www.uvicorn.org/settings/) and [cryptography authenticated encryption](https://cryptography.io/en/latest/hazmat/primitives/aead/).
