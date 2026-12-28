# Account access

## Local preview

After the normal Python and frontend installs, run `python scripts/demo.py --accounts`. The regular launcher without this flag keeps its existing account-free demonstration unless explicitly configured. Use the same hostname throughout.

- **Sign in** or **Open dashboard** opens the personal workspace after verification. Returning users have a stable, opaque account reference. Workspace results still expire after 15 minutes. Signing in again starts a fresh workspace. There is no saved bank register or cross-device history.
- **Try the bank demo** opens `/dashboard?demo=1`. Workspace requests omit the account cookie even in a signed-in browser. Guests use synthetic samples and cannot upload registers.
- For local tests, use `judge@example.test` or United States (+1) and `202 555 0112`. Read the latest six digits privately in `<NEXUS_STATE_DIR>/local-accounts/local-inbox.txt` (default state directory is `.nexus`). Every send replaces this file. The inbox and its local key are development files. Restrict directory access and never share them. No email or SMS is sent.
- **End session** ends the current dataset session. **Sign out** revokes the login and invalidates its workspace access. Local inbox mode is restricted to loopback development or tests under LOCAL_DEMO. Never serve it through a tunnel or proxy.

## Supabase Auth with your own delivery services

1. Use a dedicated Supabase project. Configure [custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp) and enable email sign-in. Use the [email OTP template](https://supabase.com/docs/guides/auth/auth-email-passwordless) with `{{ .Token }}` in the Magic Link email. Enable [phone sign-in](https://supabase.com/docs/guides/auth/phone-login) and configure your SMS provider. Enable new users for first-time sign-in. Configure six digits and a ten-minute lifetime in both channels. Verify sender restrictions, destination permissions and local requirements with each provider. The phone picker lists numbering regions, not delivery guarantees.
2. Set these values using the backend environment or secret provider. Never commit credentials. Set `SUPABASE_URL` to your hosted HTTPS project origin and `SUPABASE_PUBLISHABLE_KEY` to its [publishable key](https://supabase.com/docs/guides/getting-started/api-keys). No service-role key or database access is needed. Set `NEXUS_ACCOUNT_SECRET` to at least 32 random bytes encoded as text using the existing secret provider. Keep it stable. Replacing it invalidates sessions and changes pseudonymous identity mappings.
3. Set backend `NEXUS_ACCOUNT_MODE=optional` and `NEXUS_OTP_PROVIDER=supabase`. Build the frontend with `NEXT_PUBLIC_ACCOUNT_MODE=optional`. Optional means a separate guest demo is allowed. For a fully closed demo use `required` on both. Omit the variables to keep the original account-free demo. Do not use the local launcher flag for real providers.
4. Use same-origin HTTPS with a gateway for `/api/v1` or HTTPS subdomains on the same site. Set `CORS_ORIGINS` to the exact frontend origin in a JSON array, and `NEXT_PUBLIC_API_URL` before building if needed. The ASGI server must see HTTPS via trusted infrastructure. Unrelated default Vercel and Render domains will not work with a SameSite Strict login cookie. Never trust arbitrary forwarding headers.
5. Rehearse on staging with controlled test accounts. Check both deliveries, wrong and expired codes, replay, resend, sign-out, an account switch and guest isolation. Configure Supabase Auth limits and provider spending alerts independently. Test accounts only until retention, deletion, support, privacy and provider terms are reviewed.

## Security boundary

- The backend sends to Supabase Auth over HTTPS and [verifies the code](https://supabase.com/docs/reference/javascript/auth-verifyotp) for the original channel and recipient. It checks the confirmed contact and uses the returned user UUID. Provider tokens are discarded. No automatic linking of a phone to an email is performed. The login creates no institutional role.
- The API issues a random, one-hour HttpOnly SameSite Strict session cookie with Secure and the __Host- prefix on HTTPS. The local development cookie is loopback-only. The gateway verifies workspace ownership on each dataset request. The browser keeps workspace credentials in memory. Supabase-side changes such as revocation do not automatically end an existing NEXUS session before its expiry.
- The launch profile remains synthetic. Existing OIDC, proxy identity, encrypted institutional data and public-mode restrictions still apply. Supabase OTP alone does not satisfy those deployment gates. Never put real bank data in this preview.
- Per destination, allow one send in 60 seconds and five per hour. Allow 15 sends per peer and 100 total per hour. Verification is limited to five attempts per challenge, ten per destination and 25 per peer in ten minutes. A fresh challenge replaces the previous one. Limits apply even if delivery fails. HTTP 429 can outlast the on-screen cooldown.
- Accounts, session digests and counters use SQLite in a private persistent state directory. Use one host. Multiple isolated files split limits and sessions. The API retains pseudonymous account IDs, stores no raw contact in this database, and prunes expired challenges and counters during subsequent requests. Keep backups private. Provider-side retention is separate. Configure edge abuse controls before public access. Do not enable CAPTCHA without adding the corresponding client token handling.

## Reproduce checks

Run `python -m pytest -q backend/tests/test_accounts.py`. The suite checks mocked Supabase replies, HTTPS cookies, rate limits, ownership, replay, expiry and invalid inputs. No live provider is contacted.

For the Chrome check start `python scripts/demo.py --accounts --frontend-port 3001 --backend-port 8001`. From `frontend`, set `PW_CHANNEL=chrome` and run `node tests/accounts.mjs` with the same absolute state directory if customized. Allow a full minute for resend. Use a fresh private test state directory for repeated runs to avoid real cooldowns. The test refuses to proceed without the local inbox notice.
