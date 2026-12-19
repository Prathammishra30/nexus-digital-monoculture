# Authentication scope

No password store, login accounts, email flow, roles directory, MFA, refresh token or reset service. A random 32-byte URL-safe bearer issued by POST /api/v1/sessions authorizes a temporary synthetic workspace. A new session gets a new token. Expiry is 900 seconds with no silent extension. Credentials are in tab memory, sent explicitly and excluded from URLs. There is no ambient auth cookie, so traditional cookie-based CSRF is not the credential model. A stolen bearer can be replayed until expiry or revocation. CORS does not authenticate non-browser clients.

End session calls DELETE /api/v1/sessions/current for current and comparison workspaces. An already expired capability returns 401. A failed call can require a retry. Reloading or switching workspaces does not revoke earlier access. Digest recovery applies only to synthetic ledger sessions. Browser privacy and maturity restart tests verify deletion and replay boundaries.

Settings reject production, staging, unknown modes, public debug and unsafe origins. Keep the listener local. Real deployment requires institution identity, phishing-resistant privileged access, recovery and rotation, account lifecycle and audit integration before handling any bank data.
