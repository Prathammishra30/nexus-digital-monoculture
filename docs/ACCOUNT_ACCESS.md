# Account access

## Local preview

After the normal Python and frontend installs, run `python scripts/demo.py --accounts`. The regular launcher without this flag keeps its existing account-free demonstration unless explicitly configured. Use the same hostname throughout.

- **Sign in** or **Open dashboard** opens the personal workspace after verification. Returning users have a stable, opaque account reference. Workspace results still expire after 15 minutes. Signing in again starts a fresh workspace. There is no saved bank register or cross-device history.
- **Try the bank demo** opens `/dashboard?demo=1`. Workspace requests omit the account cookie even in a signed-in browser. Guests use synthetic samples and cannot upload registers.
- For local tests, use `judge@example.test` or United States (+1) and `202 555 0112`. Read the latest six digits privately in `<NEXUS_STATE_DIR>/local-accounts/local-inbox.txt` (default state directory is `.nexus`). Every send replaces this file. The inbox and its local key are development files. Restrict directory access and never share them. No email or SMS is sent.
- **End session** ends the current dataset session. **Sign out** revokes the login and invalidates its workspace access. Local inbox mode is restricted to loopback development or tests under LOCAL_DEMO. Never serve it through a tunnel or proxy.

## Supabase Auth with your own delivery services

1. Create a separate test project in the [Supabase dashboard](https://supabase.com/dashboard). Keep the database password in your password manager. NEXUS does not use it. Under **Authentication → Sign In / Providers**, allow new users and enable email sign-in with confirmation.
   - Under **Authentication → Emails → SMTP Settings**, enable [custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp). Enter your sender address, sender name, host, port, SMTP user and password directly in Supabase. Keep SMTP and SMS credentials out of NEXUS.
   - Under **Emails → Templates**, edit **both Confirm sign up and Magic link or OTP**. New or unconfirmed addresses can receive the first template while returning users receive the second. Use subject `Your NEXUS sign-in code` and this HTML body in each, following the [Supabase OTP guide](https://supabase.com/docs/guides/auth/auth-email-passwordless).

     ```html
     <h2>Sign in to NEXUS</h2>
     <p>Enter this code in the NEXUS window where you requested it.</p>
     <p><strong>{{ .Token }}</strong></p>
     <p>Never share your code. If you didn't request it, ignore this email.</p>
     ```

   - Under **Sign In / Providers → Phone**, enable [phone sign-in](https://supabase.com/docs/guides/auth/phone-login). Configure your SMS provider and enable only approved destination countries at the provider. Confirm sender registration and test-number restrictions. The phone picker lists numbering regions and does not guarantee delivery.
   - Set backend `NEXUS_EMAIL_OTP_DIGITS` to the project's Email OTP length (6, 7 or 8, default 6). Local test codes and SMS stay at six digits. NEXUS challenges expire after 600 seconds. Check [Auth rate limits](https://supabase.com/docs/guides/auth/rate-limits), including a 60-second minimum send interval. Use provider spending controls. A fixed test code or an accepted send request cannot verify delivery.
2. Set these values using the backend environment or secret provider. Never commit credentials. Set `SUPABASE_URL` to your hosted HTTPS project origin and `SUPABASE_PUBLISHABLE_KEY` to its [publishable key](https://supabase.com/docs/guides/getting-started/api-keys). No service-role key or database access is needed. Set `NEXUS_ACCOUNT_SECRET` to at least 32 random bytes encoded as text using the existing secret provider. Keep it stable. Replacing it invalidates sessions and changes pseudonymous identity mappings.
3. Set backend `NEXUS_ACCOUNT_MODE=optional` and `NEXUS_OTP_PROVIDER=supabase`. Build the frontend with `NEXT_PUBLIC_ACCOUNT_MODE=optional`. Optional means a separate guest demo is allowed. For a fully closed demo use `required` on both. Omit the variables to keep the original account-free demo. Do not use the local launcher flag for real providers.
4. Use same-origin HTTPS with a gateway for `/api/v1` or HTTPS subdomains on the same site. Set `CORS_ORIGINS` to the exact frontend origin in a JSON array, and `NEXT_PUBLIC_API_URL` before building if needed. The ASGI server must see HTTPS via trusted infrastructure. Unrelated default Vercel and Render domains will not work with a SameSite Strict login cookie. Never trust arbitrary forwarding headers.
5. Rehearse on HTTPS staging with controlled test accounts. Confirm the login screen has no local inbox notice. Test a new email and then the same email again after sign-out and cooldown. Check the same account ID returns. Repeat with a phone you control. Confirm actual receipt, dashboard load, sign-out and guest isolation. Use local tests for wrong and expired codes, replay and request limits. Record only channel, time and outcome. Keep codes, phone numbers and screenshots containing credentials private. Test accounts only until retention, deletion, support, privacy and provider terms are reviewed.

## Resend and Twilio Verify setup for NEXUS

Use the Chrome profile that owns the test project. Confirm its name before saving changes.

1. Create a dedicated [sending-only Resend key](https://resend.com/docs/dashboard/api-keys/permissions). Use [Resend SMTP](https://resend.com/docs/send-with-supabase-smtp) with host `smtp.resend.com`, port `465`, username `resend`, and the key as the SMTP password. Set sender name to NEXUS. For the first test, sender `onboarding@resend.dev` can only reach the address registered to the Resend account. [Verify your own sending domain](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain) before testing other recipients. Configure both templates above.
2. Open Twilio Console → Identity → Verify. [Trial accounts](https://www.twilio.com/docs/usage/trials/try-out-verify) can send only to verified test numbers and may restrict service creation. If the account does not expose a usable service, stop before upgrading. A trial console message alone does not test Supabase or NEXUS.
3. In Supabase Phone settings choose **Twilio Verify**. Use the matching Twilio Account SID, Auth Token and [Verify Service SID](https://www.twilio.com/docs/verify/api/service) starting with `VA`. Keep credentials in Supabase. Use six digits and leave any fixed test numbers empty for real delivery.
4. On a dedicated Twilio account, open Verify → Settings → [Geo permissions](https://www.twilio.com/docs/verify/preventing-toll-fraud/verify-geo-permissions). Choose SMS fraud monitoring where available for India, United States, United Kingdom, Canada, Australia, United Arab Emirates and Singapore. Disable unused destinations and voice. Do not change a shared account's permissions without checking other applications. Review provider restrictions for each country before promising coverage.

## Security boundary

- The backend sends to Supabase Auth over HTTPS and [verifies the code](https://supabase.com/docs/reference/javascript/auth-verifyotp) for the original channel and recipient. It checks the confirmed contact and uses the returned user UUID. Provider tokens are discarded. No automatic linking of a phone to an email is performed. The login creates no institutional role.
- The API issues a random, one-hour HttpOnly SameSite Strict session cookie with Secure and the __Host- prefix on HTTPS. The local development cookie is loopback-only. The gateway verifies workspace ownership on each dataset request. The browser keeps workspace credentials in memory. Supabase-side changes such as revocation do not automatically end an existing NEXUS session before its expiry.
- The launch profile remains synthetic. Existing OIDC, proxy identity, encrypted institutional data and public-mode restrictions still apply. Supabase OTP alone does not satisfy those deployment gates. Never put real bank data in this preview.
- Per destination, allow one send in 60 seconds and five per hour. Allow 15 sends per peer and 100 total per hour. Verification is limited to five attempts per challenge, ten per destination and 25 per peer in ten minutes. A fresh challenge replaces the previous one. Limits apply even if delivery fails. HTTP 429 can outlast the on-screen cooldown.
- Accounts, session digests and counters use SQLite in a private persistent state directory. Use one host. Multiple isolated files split limits and sessions. The API retains pseudonymous account IDs, stores no raw contact in this database, and prunes expired challenges and counters during subsequent requests. Keep backups private. Provider-side retention is separate. Configure edge abuse controls before public access. Do not enable CAPTCHA without adding the corresponding client token handling.

## Reproduce checks

### Receive a real email on your own test account

Run this separately from the fictional inbox. Your project must have email sign-in and custom SMTP enabled. Match the project's OTP length with `NEXUS_EMAIL_OTP_DIGITS` in the ignored `.nexus/supabase.env` and check both templates above.

1. In your Supabase project's **Connect** dialog find the project URL and publishable key. The test can prompt for both and save them in the Git-ignored `.nexus/supabase.env` when that file is empty or missing. Alternatively, set just these two values in that file manually. Do not enter SMTP credentials, service-role keys or a database password.

   ```dotenv
   SUPABASE_URL=
   SUPABASE_PUBLISHABLE_KEY=
   ```

2. From the repository root with the backend virtual environment active, run `python -m scripts.check_email_otp`. The window uses Python's Tk support. It checks the key and email provider setting against Supabase Auth before asking for a recipient. Verify the project address and enter an inbox you control. With the Resend test sender use your own Resend account email. Confirming the address requests **one real message** and may create a Supabase user. Cancel before confirming to send nothing.
3. Type the code privately in the NEXUS test window. An accepted send request does not establish receipt. Success requires Supabase verification, a working session, a protected graph read, logout and denial of the previous session. Requests to the NEXUS API run inside the test process. Supabase requests use real HTTPS. This does not test deployed browser cookies, TLS termination, CORS or SMS. No data is sent through the local preview server.
4. If the email is missing, check spam, Supabase Auth logs and Resend's email delivery status. Check that the sender and recipient are permitted. Wait for the cooldown before requesting another message. Keep logs, keys and codes private.

### Offline tests

Run `python -m pytest -q backend/tests/test_accounts.py`. The suite checks mocked Supabase replies, HTTPS cookies, rate limits, ownership, replay, expiry and invalid inputs. No live provider is contacted.

For the Chrome check start `python scripts/demo.py --accounts --frontend-port 3001 --backend-port 8001`. From `frontend`, set `PW_CHANNEL=chrome` and run `node tests/accounts.mjs` with the same absolute state directory if customized. Allow a full minute for resend. Use a fresh private test state directory for repeated runs to avoid real cooldowns. The test refuses to proceed without the local inbox notice.

## Hosted synthetic demo

On Render set NEXUS_ACCOUNT_MODE to optional, NEXUS_OTP_PROVIDER to supabase, NEXUS_EMAIL_OTP_DIGITS to the configured OTP length and CORS_ORIGINS to the exact HTTPS frontend origins as a JSON array. Supply SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and a random NEXUS_ACCOUNT_SECRET on the backend only. When using the Resend test sender set NEXUS_TEST_INBOX to the single permitted recipient. This restricts the NEXUS send route to that address and disables SMS there. Also enforce quotas at Supabase. Switch senders and verify delivery before lifting this restriction.

Set a separate random NEXUS_GATEWAY_SECRET of at least 32 bytes on both hosts, server-side only. Build the Vercel frontend with NEXT_PUBLIC_ACCOUNT_MODE set to optional and NEXT_PUBLIC_API_URL set to https://nexus-digital-monoculture.onrender.com/api/v1. This pairing uses the same-origin Next.js gateway so the secure Strict session cookie stays on the NEXUS site. Keep the fixed destination and disallow redirects. Check /api/nexus/account/status, email sign-in, sign-out and /dashboard?demo=1 on each configured origin. The guest route omits cookies.

A free service restart can discard local SQLite sessions and rate counters. Keep this deployment synthetic and single-instance. Provide durable storage and shared abuse controls before opening access more widely.

## Public login on the Vercel hostname

Use the existing HTTPS hostname without changing DNS. Keep the demo on /dashboard?demo=1. Sessions bind workspaces to one login, and different logins are isolated even on the same account. This is not durable storage of dashboard edits.

1. In Supabase Authentication → URL Configuration, add exactly https://nexus-digital-monoculture.vercel.app/login as a redirect. Keep development URLs separate. In Google Cloud create an external Web application client with the HTTPS Supabase callback shown in Authentication → Sign In / Providers → Google. Enter the client ID and secret there only. Authorize only the required identity scopes and publish the consent screen for external users after testing. Follow [Supabase Google setup](https://supabase.com/docs/guides/auth/social-login/auth-google).
2. The production login page asks the API whether Google is enabled. Changes may take one minute. The server holds a per-browser PKCE verifier in a ten-minute secure HttpOnly cookie. A second attempt in the same browser replaces it. The login page strips the callback code and posts it to the API. Never log query strings or authentication payloads. Provider tokens stay server-side. Both methods map to the Supabase user ID.
3. For limited email trials, [verify a single sender in SendGrid](https://www.twilio.com/docs/sendgrid/ui/sending-email/sender-verification). In Supabase [custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp), use that exact From address, smtp.sendgrid.net, port 587, username apikey and a Mail Send key as the SMTP password. Keep the OTP templates and digit count in sync. Confirm delivery on an authorized second inbox before lifting NEXUS_TEST_INBOX on Render. Leave NEXUS_SMS_ENABLED unset until an SMS provider is tested. Single sender verification is for testing. Check provider limits, deliverability, sender authentication and abuse controls before general release.
4. Verify login, logout, session expiry and cross-account denial in two separate browsers. A Google provider enabled in Supabase alone does not establish public consent or prove delivery. Never use a shared account for judges.
