# Phase 5D — Remaining Human, Infrastructure, and Legal Actions

This consolidated checklist records every action that **cannot** be completed or claimed in a local engineering environment. No legal identities, approvals, certifications, or hosted infrastructure claims have been invented.

---

## 1. Operator & Legal Decisions (Before Public Access or Real Data)

| # | Decision / Action | Owner Role | Target Gate | Status |
| :--- | :--- | :--- | :--- | :--- |
| L1 | Name legal entity / operator, registered address, grievance officer, and monitored security disclosure contact (`SECURITY.md`, `/privacy-policy`, `/terms-and-conditions`). | Legal / Founder | Public / Staging | OPEN |
| L2 | Counsel review of DPDP Act (incl. phased commencement dates), IT Act / SPDI transition, GDPR/ePrivacy applicability, and RBI Directions (`RBI/DoS/2026-27/437` paras 72(3), 79, 131 & Outsourcing Directions). | Legal / Compliance | Public / Bank Use | OPEN |
| L3 | Approve formal effective dates, versioned Terms acceptance mechanism, lawful basis, cross-border transfer agreements (if enabling Gemini), and official data-retention schedule (e.g., CERT-In 180-day ICT log review). | Legal / DPO | Public / Bank Use | OPEN |
| L4 | Review flagged transitive dependency licenses from `artifacts/phase-5d/license-compliance.json`: Python `certifi` (`MPL-2.0`), `meteorjson` (`MPL-2.0 AND (Apache-2.0 OR MIT)`); npm dev-only `axe-core` / `@axe-core/playwright` (`MPL-2.0`), optional Next native `@img/sharp-win32-x64` / `@img/sharp-wasm32` (`LGPL-3.0-or-later`). | Legal Counsel | Redistribution / Commercial | OPEN |
| L5 | Approve production RPO, RTO, backup schedule, retention window, and KMS/off-site key custody (updating `config/backup_policy.json` placeholders). | Operations / Risk Owner | Staging / Prod | OPEN |
| L6 | Review historical Git scan (`artifacts/phase-5d/history-scan.json`, 3 historical placeholder matches) and rotate any credential if ever reused outside this repo. | Security Owner | Pre-Public | OPEN |
| L7 | Approve external pitch deck, hackathon video, and claims register (confirming zero unverified real-bank/customer/compliance claims). | Project Lead | Hackathon Submission | OPEN |

---

## 2. Infrastructure Provisioning (Before Staging / Production)

| # | Infrastructure Item | Target Gate | Effort Estimate |
| :--- | :--- | :--- | :--- |
| I1 | Managed OIDC Identity Provider (Entra ID / Okta / Keycloak / Auth0) enforcing phishing-resistant MFA (FIDO2/WebAuthn) for privileged roles (`AUTH_MODE=oidc`). | Staging / Bank Use | 2–5 days |
| I2 | Managed TLS ingress / reverse proxy, DNS, WAF (edge rate limiting including OPTIONS preflights), HSTS (`TLS_ENABLED=true`). | Staging / Public | 1–2 days |
| I3 | Managed Redis cluster (`rediss://`, HA, TLS, AUTH) wired to `RATE_LIMIT_BACKEND=redis`. | Staging / Prod | 1 day |
| I4 | Managed Secrets Manager / HashiCorp Vault (`SECRET_PROVIDER=vault`, HTTPS, automated 90-day key/secret rotation, `NEXUS_BACKUP_KEY_B64`). | Staging / Prod | 1–2 days |
| I5 | Managed encrypted relational DB (e.g., Postgres with RLS) or KMS-encrypted volume storage replacing single-node SQLite before multi-replica or real bank data. | Bank Use | 3–7 days |
| I6 | Docker-equipped runner executing `docker build` + Trivy image scans (`container-hardening` job in `.github/workflows/ci.yml`), image signing (cosign/Sigstore), and SBOM archiving. | Staging | 0.5–1 day |
| I7 | Managed Prometheus / Grafana / OTel Collector / SIEM (immutable WORM 180+ day retention, NTP clock sync) and paging webhook (`ALERT_WEBHOOK_URL`, on-call runbook). | Staging / Prod | 2–3 days |
| I8 | Off-site encrypted backup bucket (Object Lock) + automated cron executor running `scripts/backup_manager.py` logic with KMS-backed keys. | Staging / Prod | 1–2 days |
| I9 | Hosted GitHub Actions execution (requires explicit authorization to push branch), branch protection, SHA-pinned Actions, and `staging-approval` environment reviewer setup. | Staging | 0.5 day |
| I10 | Approved isolated Gemini test environment (`GEMINI_API_KEY`, data-residency & zero-retention DPA verified) if live LLM classification is required. | Optional Live AI | 0.5 day |

---

## 3. Independent Human Verification & Physical Device Test Plan

### 3.1 Independent Code & Security Certification
- Assign an independent qualified engineer (non-author) to review Phase 5C + 5D PR diff (`docs/production-readiness/code-review.md` and `phase-5d-final-report.md` are self-reviews, **not** independent reviews).
- Commission an independent third-party penetration test and OWASP ZAP DAST scan against the isolated staging deployment before handling any real bank data.

### 3.2 Physical-Device & Screen-Reader Test Plan (Cannot Be Claimed via Emulation)
Run on real hardware after deploying the production frontend (`next build --webpack && next start`):

| Matrix Item | Device / Assistive Tech | Checks Required | Pass Criterion |
| :--- | :--- | :--- | :--- |
| Windows Screen Reader | NVDA + Chrome/Firefox | Navigate all 11 views & 4 policy pages via Tab/Shift+Tab/Headings/Landmarks; trigger Kill Switch, read live counters (`aria-live`), open/close mobile drawer (`Escape`), read Synapse native table headers. | All interactive controls announced with role/name/state; no keyboard trap; dynamic impact updates announced. |
| macOS Screen Reader | VoiceOver + Safari | Same 11-view + policy flow; verify skip link focus landing & modal dialog focus restoration. | Focus order logical; Escape restores trigger focus. |
| iOS Real Device | iPhone (Safari + VoiceOver) | 390px-class viewport, portrait & landscape, pinch-zoom 200%, virtual keyboard inside Cortex textarea & Data Sources upload, touch pan/zoom on Synapse/Kill Switch, notch safe-area. | No clipped controls, no blocked submit button under keyboard, smooth touch scroll. |
| Android Real Device | Android phone (Chrome + TalkBack) | Same touch, orientation, TalkBack, font-scale 130–200%, reduced-motion setting. | No overlapping text, readable contrast, animations disabled when requested. |
| Tablet | iPad / Android tablet (768–1024px) | Split-panel layouts, graph interaction, print/export PDF preview. | Readable layout without horizontal overflow or internal clipping. |
| Forced Colors & Zoom | Windows High Contrast (`forced-colors: active`) + 400% browser zoom | Verify focus outlines, badges (`SYNTHETIC`, `NO-GO`), Kill Switch red/green state indicators do not rely solely on color. | Every state distinguishable by text/icon + outline; no loss of content or functionality. |

---

## 4. Hackathon Submission Steps (Non-Code)
- Record the 2–3 minute video using `python scripts/demo.py --recording` on the actual presentation machine.
- Review slide deck claims against `docs/production-readiness/claims-register.md` and `ai-capability-matrix.md`.
- Confirm explicit authorization before any `git push`, PR merge, or public deployment.
