# Phase 5D — Final Production-Readiness Report

**Baseline Commit:** `bdf70fbb5af851068a5e80e9c315db39b1a06c06` (`feat/phase-5c-production-readiness`)  
**Implementation Commit Verified (Clean Checkout):** `f428ad6c5a072dc58b4256ea0dd283a8192e7c55` (`feat/phase-5d-production-readiness`)  
**Criteria Baseline:** Original 20 checks from [production-checklist.md](production-checklist.md) (unchanged; zero criteria weakened).  
**Companion Docs:** [phase-5d-gap-analysis.md](phase-5d-gap-analysis.md) · [ai-capability-matrix.md](ai-capability-matrix.md) · [remaining-human-actions.md](remaining-human-actions.md)  
**Sanitized Evidence:** [`artifacts/phase-5d/`](../../artifacts/phase-5d/)

---

## 1. Executive Release Decisions

| Target Environment | Decision | Basis |
| :--- | :---: | :--- |
| **Local development** | **READY** | Clean-checkout build, locked Python/npm installs, `0` warnings, `583` passing executions, `TenantStore` & `Ledger` v1 migrations verified. |
| **Synthetic hackathon demo (local)** | **READY** | `python scripts/demo.py --recording --check` passes without Docker (`HTTP 200` on `/health` and `/`); `10/10` quick rehearsals + mobile touch rehearsal pass with `0` page errors. |
| **Hackathon submission (Round 1)** | **READY (pending human review `L7`)** | Working prototype, honest `SYNTHETIC` and `NO-GO` labels, reproducible docs; team must record final 2–3 min video and approve slide claims (`L7`). |
| **Isolated staging deployment** | **NOT READY** | Requires managed IdP (`I1`), TLS/WAF (`I2`), Redis (`I3`), Vault/Secrets Manager (`I4`), Docker/Trivy runner (`I6`), telemetry/alert sink (`I7`), off-site backup (`I8`), authorized push/hosted CI (`I9`). |
| **Public internet service** | **NOT READY** | Blocked by staging items plus legal entity/counsel/policy approvals (`L1–L4, L6`), independent code review, DAST/pentest, and physical-device/screen-reader sign-off. |
| **Real bank / regulated production** | **NOT READY** | Blocked by all items above plus managed encrypted DB/RLS (`I5`), approved RPO/RTO (`L5`), DPDP/RBI/CERT-In legal sign-off (`L2–L3`), and third-party penetration testing. |

---

## 2. Three Separate Assessments

| Assessment Dimension | Standing | Honest Summary |
| :--- | :--- | :--- |
| **1. Engineering implementation completeness** | **Substantially complete (local scope)** | All locally implementable code, adapters, policies, CI workflows, hardened Dockerfiles/compose, SBOM/license tooling, DR/AI-rollback drills, telemetry/alerts, and documentation are implemented with **zero new runtime dependencies**. Only container-image runtime verification (no Docker daemon), hosted CI execution (no push auth), external managed services, and real hardware/human reviews remain outside local scope. |
| **2. Local verification completeness** | **Complete for runnable local tooling** | `287` unique tests (`583` passed executions, `0` failed, `1` expected Torch skip in light venv, `0` warnings) passed from a clean checkout of `f428ad6`, plus 3-engine Playwright (`Chrome`, `Firefox`, `WebKit`) + axe + privacy + mobile + `10/10` quick rehearsals, `demo.py --recording --check`, `pip-audit` (3 locks), `npm audit`, `detect-secrets`, `check_history.py`, SBOM/license scans, `backup_manager`, `recovery_drill --rollback`, `benchmark_suite`, and 6/6 Oracle checkpoint checks. **Not run locally:** Docker/Trivy/Syft/Grype, `bandit`/`semgrep`/`gitleaks`, hosted GitHub Actions, live Gemini API, physical devices/screen readers, the 150s paced Chrome rehearsal (last run in 5C: `150.035 s`), and the doubled-root-font probe (last run in 5C). |
| **3. Real production operational readiness** | **NOT READY (5 PASS / 15 PARTIAL)** | Identical strict `PASS` count to Phase 5C under unchanged Phase 5C criteria because the remaining gaps are real managed infrastructure, independent human review, legal approval, physical devices, and external security testing — none of which can be substituted by local code or mocks. |

---

## 3. Clean-Checkout Verification Matrix (Stage 11)

Executed against an isolated clone (`git clone --no-hardlinks`) of `f428ad6c5a072dc58b4256ea0dd283a8192e7c55` with fresh `.venv-light` (`requirements-phase4a.lock`), repo `.venv-oracle` (for Torch tests), and fresh `npm --prefix frontend ci` (`150` packages, `0` vulnerabilities).

### 3.1 Unique Tests vs. Repeated Executions

| Suite | Passed | Failed | Skipped | Warnings | Unique Tests | Repeat / Overlap Note |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| Lightweight pytest (`.venv-light`, coverage) | 260 | 0 | 1 | 0 | 260 | Skips `tests/unit/test_oracle_neural.py` (no `torch`). Includes 10 new Phase 5D tests (`test_identity_isolation.py`: 5; `test_security_5d.py`: 5). |
| Neural pytest (`.venv-oracle`) | 264 | 0 | 0 | 0 | +4 | Re-runs the same 260 tests plus 4 Torch neural tests. |
| Frontend unit (`npm test`) | 9 | 0 | 0 | 0 | 9 | Distinct. |
| Playwright E2E (`Chrome`, `Firefox`, `WebKit`, `AXE=1`) | 36 | 0 | 0 | 0 | 12 | 12 workflow/view/width/error/accessibility specs × 3 engines. |
| Playwright privacy (`Chrome`, `Firefox`, `WebKit`, `AXE=1`) | 3 | 0 | 0 | 0 | 1 | 1 policy/storage/network/revocation spec × 3 engines. |
| Rehearsal mobile touch (`REHEARSE=mobile AXE=1`) | 1 | 0 | 0 | 0 | 1 | Parameterized guided-tour spec at mobile touch viewport (`11565 ms`, `1` kill request, `0` page errors). |
| Rehearsal quick (`REHEARSE=quick TOURS=10`) | 10 | 0 | 0 | 0 | 0 | Same parameterized guided-tour spec repeated 10× (`3998–4921 ms`, `1` kill request each, `0` page errors). |
| **Total Phase 5D clean-checkout test runs** | **583** | **0** | **1** | **0** | **287 unique** | **296 repeated executions** across runtimes/engines/loops. |

Phase 5C baseline comparison (reconciled in [phase-5d-gap-analysis.md](phase-5d-gap-analysis.md)): `565` passed executions / `278` unique tests (plus `18` uncounted `browsers.txt` reruns) and `136` NetworkX warnings. Phase 5D added `+10` unique Python tests (`278 → 288` minus the un-rerun `localLab.spec.ts` probe = **`287` unique executed in 5D**) and reduced warnings to **`0`**.

### 3.2 Additional Clean-Checkout Checks

| Check | Result | Evidence |
| :--- | :--- | :--- |
| Statement & branch coverage (`.venv-light`, instrumented) | **88.39%** statements (`5841/6608`), **77.82%** branches (`1130/1452`), **86.49%** combined (`767` missed lines, `216` partial branches, `3` excluded) | [coverage-clean.json](../../artifacts/phase-5d/coverage-clean.json) |
| Frontend `typecheck` / `lint` / `next build --webpack` | **0** errors / **0** warnings / 7 static+SSG routes built (`/`, `/404`, 4 policy pages) | [browser-verification.txt](../../artifacts/phase-5d/browser-verification.txt) |
| Migrations (`Ledger` v1 + `TenantStore` v1) | `0 → 1` init, reopen, and drift rejection **PASS** | `pytest` + clean checkout |
| Recording startup (`demo.py --recording --check`, ports `3286`/`8286`) | `HTTP 200` on `/health` and `/`, no Docker required **PASS** | Clean-checkout Stage 11A log |
| Dependency & secret scans | `pip-audit`: `0` vulns (`35`/`63`/`73` deps); `npm audit`: `0` vulns (`217` entries); `detect-secrets`: `0` findings (`{}`); `check_history.py`: `623` history / `38` binary / `16` bundle, `3` historical placeholder matches | [`pip-audit-*.json`](../../artifacts/phase-5d/), [npm-audit.json](../../artifacts/phase-5d/npm-audit.json), [detect-secrets.json](../../artifacts/phase-5d/detect-secrets.json), [history-scan.json](../../artifacts/phase-5d/history-scan.json) |
| SBOM & license compliance | CycloneDX 1.5 SBOMs: `63` (light Python), `73` (neural Python), `150` (npm); `0` `UNKNOWN` licenses; `2` Python MPL-2.0, `2` dev npm MPL-2.0, `2` optional npm LGPL-3.0-or-later flagged for legal review | [`sbom-*.cdx.json`](../../artifacts/phase-5d/), [license-compliance.json](../../artifacts/phase-5d/license-compliance.json) |
| Integrated gateway smoke | `Oracle 60 fallback verified`, `Cortex OFFLINE_DETERMINISTIC`, 3 Mirror experiments, `SYNTHETIC [12, 12, 38] 60 5` | [gateway-smoke.txt](../../artifacts/phase-5d/gateway-smoke.txt) |
| Architecture & compile checks | `compileall`, `validate_architecture.py` (`OK`), `ci.yml`/`tests.yml` `yaml.safe_load()` (`OK`), `git diff --check` clean | Local Stage 10 |

Note on `artifacts/phase-5d/browser-verification.txt`: verified `0` matches for `Bearer`, `eyJ` JWTs, `api_key`/`client_secret`/`authorization` literals, and local user paths.

---

## 4. Updated Twenty-Check Scorecard (Strict Phase 5C Criteria)

Allowed statuses only: `PASS`, `PARTIAL`, `FAIL`, `BLOCKED`, `UNVERIFIED`, `NOT APPLICABLE`.  
**Summary:** **5 `PASS`** (scoped to implemented synthetic/local release boundary) · **15 `PARTIAL`** · **0 `FAIL`** · **0 `BLOCKED`** · **0 `UNVERIFIED`** · **0 `NOT APPLICABLE`**.

| # | Check | 5C | 5D | Key Phase 5D Evidence / Progress |
| :-: | :--- | :-: | :-: | :--- |
| 01 | **Authentication** | PARTIAL | **PARTIAL** | Implemented `AUTH_MODE=oidc` (`JWKSVerifier` RS256/ES256/EdDSA, rotation, RFC 6238 TOTP, MFA `amr`/`acr`, `TenantStore` revocation, `validate_production()` fail-closed, `LocalOIDCHarness`). |
| 02 | **Authorization** | PARTIAL | **PARTIAL** | Implemented 6-role RBAC matrix, MFA on `PRIVILEGED_PERMISSIONS`, `TenantStore` mandatory `WHERE tenant_id = ?`, tenant-scoped caches/exports/deletion, SHA-256 hash-chained `privileged_audit`, negative IDOR tests (`403`/`404`). |
| 03 | **Input validation** | PASS | **PASS** | Preserved CSV/JSON, 0/80/81-row bounds, hostile-text and Pydantic caps; added OIDC/Vault/institutional validation with zero regressions. |
| 04 | **Database transactions** | PASS | **PASS** | `Ledger` v1 unchanged (`WAL`/`FULL`/FK/idempotency); separate `TenantStore` v1 adds `WAL`, `FULL`, `foreign_keys=ON`, `secure_delete=ON`, atomic non-resurrecting deletion. |
| 05 | **API rate limiting** | PARTIAL | **PARTIAL** | Added `LocalSlidingWindowLimiter` (per-tenant/per-principal quotas) + dependency-free `RedisRateLimiter` (RESP2 + atomic Lua, TLS-capable, fail-closed) tested against loopback mock; `concurrent_8` cleanly gated `16/32` with `429` (`0` 5xx). |
| 06 | **Error handling** | PASS | **PASS** | Safe API errors, disconnect/timeout/malformed-graph recovery, Cortex/Mirror/Oracle safe fallbacks, fail-closed prod config & Redis limiter verified. |
| 07 | **Automated testing** | PASS | **PASS** | `287` unique / `583` passed executions, `0` failed, `0` warnings, `88.39%` stmt / `77.82%` branch coverage, clean checkout + 3-engine E2E/axe/privacy + mobile + `10/10` quick rehearsals. |
| 08 | **Secret management** | PARTIAL | **PARTIAL** | Added `EnvSecretProvider`, `FileMountSecretProvider`, `HttpVaultSecretProvider` (KV v2, HTTPS/loopback, TTL cache), `validate_production()` refusing plaintext env, extended `SensitiveDataFilter` (JWT/API key/PII), `detect-secrets` `0` findings. |
| 09 | **Dependency scanning** | PARTIAL | **PARTIAL** | Generated CycloneDX 1.5 SBOMs (`63`/`73`/`150`), SPDX license inventory (`0` `UNKNOWN`, flagged MPL/LGPL items), `pip-audit` `0` vulns, `npm audit` `0` vulns. |
| 10 | **Database migrations** | PASS | **PASS** | `Ledger` v1 `0→1`/reopen/drift/rollback (`1c51b11`) preserved intact; `TenantStore` v1 `0→1`/reopen/drift rejection verified. |
| 11 | **Deployment pipelines** | PARTIAL | **PARTIAL** | Strengthened `ci.yml` & `tests.yml` (neural tests, 3-engine browser + 10 rehearsals, `recovery_drill --rollback`, `backup_manager`, `check_history`, SBOM/license artifacts, `container-hardening` Docker+Trivy SARIF, manual `staging-gate`); YAML + local jobs verified. |
| 12 | **Application monitoring** | PARTIAL | **PARTIAL** | Added Prometheus 0.0.4 `TelemetryRegistry` + protected `GET /metrics` (`METRICS_TOKEN` or loopback demo), bounded route cardinality, latency histograms, DB/AI/provider/agent/429 counters, loopback-first `export_span_record()`, `config/alerts.json`, `AlertEvaluator` + cooldowns + loopback webhook delivery test. |
| 13 | **Request logging** | PARTIAL | **PARTIAL** | Added `RotatingFileHandler` (`0o700`/`0o600`), configurable rotation/retention + `prune_rotated_logs()`, extended JWT/PII redaction, hash-chained `privileged_audit` + `scripts/verify_audit_chain.py`. |
| 14 | **Performance testing** | PARTIAL | **PARTIAL** | Added `scripts/benchmark_suite.py` (12 samples/route, multi 2/3/4 outages, concurrent 2/4/8, 80/160/320 scaling, SQLite/TenantStore probes, CPU/wall/traced bytes, throughput `16.3` calls/s). |
| 15 | **Accessibility** | PARTIAL | **PARTIAL** | Re-verified axe-core across **Chrome, Firefox, and WebKit** (`AXE=1` on all 11 views, 4 policy pages, and Chrome mobile touch rehearsal) with zero violations. |
| 16 | **Mobile responsiveness** | PARTIAL | **PARTIAL** | Re-verified 17 emulated CSS widths on Chrome, Firefox, and WebKit plus Chrome touch walkthrough (`390×844`). |
| 17 | **Backup and recovery** | PARTIAL | **PARTIAL** | Added `config/backup_policy.json` + `scripts/backup_manager.py` (versioned AES-256-GCM via `SecretProvider`, SHA-256 manifest, tamper rejection, retention pruning, isolated `Ledger` v1 + `TenantStore` v1 restore & audit chain verification). |
| 18 | **Rollback strategy** | PARTIAL | **PARTIAL** | Verified pinned `1c51b11` Ledger v1 rollback (`79.02 ms`), decoupled `TenantStore` v1 schema, and `ai_checkpoint_rollback_drill()` (`gfsrt-73 ↔ gfsrt-41`, tamper rejected, `neural_enabled_in_app: false`, `16.87 ms`). |
| 19 | **Code review** | PARTIAL | **PARTIAL** | Fresh Stage 10 self-review fixed duplicate `ledger.close()`, `oracle.investigation` `http_request` arg, silent tenant resurrection, NetworkX warning source, and `detect-secrets` false-positive enum annotation. |
| 20 | **Security testing** | PARTIAL | **PARTIAL** | Added `test_identity_isolation.py` + `test_security_5d.py` (JWT attacks, key rotation, RBAC/MFA, IDOR, logout revocation, tenant non-resurrection, cache isolation, Vault/FileMount/Redis, audit/backup tamper, redaction, prod guard), SCA & secret scans. |

---

## 5. Remaining Gaps for Every `PARTIAL` Check

| # | Exact Missing Requirement | Why Incomplete | Required Infra / Human Action | Effort | Reproducible Verification Procedure |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 01 | Managed IdP + WebAuthn/FIDO2 MFA + approved account lifecycle/break-glass | No external IdP or TLS ingress in local lab; `LocalOIDCHarness` is loopback test only. | `I1`, `I2`, legal/security sign-off on identity policy. | 2–5 days | Configure staging `AUTH_MODE=oidc`, `OIDC_ISSUER`, `OIDC_JWKS_URL`; test real FIDO2 login, MFA-missing `403`, and revoked-token `401`. |
| 02 | Multi-replica DB RLS, external IAM group sync, onboarding governance, independent review | Single-node SQLite `TenantStore` cannot enforce multi-replica row-level policies; no external reviewer. | `I5`, IAM sync config, independent PR review. | 3–7 days | Provision Postgres with RLS; repeat cross-tenant `403`/`404` & `institutional.py` suite across 2 replicas + reviewer sign-off. |
| 05 | Managed Redis HA cluster + edge WAF rate limiting (incl. `OPTIONS` preflights) + SLA quota tiers | No `redis-server` or edge WAF locally; Redis client verified against loopback RESP2 mock only. | `I2`, `I3`, approved per-institution quota tiers. | 1–2 days | Point `RATE_LIMIT_BACKEND=redis` + `REDIS_URL=rediss://...` across 2 replicas; burst past limit from same tenant across both nodes and assert shared `429`. |
| 08 | Managed KMS/Vault + automated secret rotation + historical match review + `gitleaks` | No Vault/KMS server or `gitleaks` binary locally; 3 historical placeholders still require owner review. | `I4`, `L6`, key custody & rotation cadence sign-off. | 1–2 days | Set `SECRET_PROVIDER=vault`, rotate KV v2 secret and backup key, confirm zero-downtime refresh; run `gitleaks` in CI; sign off `L6`. |
| 09 | Container image scan (`trivy`/`grype`), continuous Dependabot/Renovate, counsel license clearance | No Docker/Trivy/Syft/Grype in local environment; MPL-2.0/LGPL-3.0-or-later require counsel decision. | `I6`, `L4`, automated SCA schedule. | 0.5–1 day + legal | Run `container-hardening` job in `.github/workflows/ci.yml` on Docker runner; verify zero unwaived High/Critical CVEs; record `L4` approval. |
| 11 | Hosted CI execution, signed container images (`cosign`), staging env, branch protection/approval gates | Branch not pushed (no authorization); no staging host or signing registry. | `I9`, `I6`, push/PR/merge approval. | 0.5–1 day | Authorize push, protect `main`, require green `ci.yml` matrix + `staging-approval` gate, verify cosign signature on pulled digest. |
| 12 | Managed Prometheus/Grafana/OTel Collector, paging webhook (PagerDuty/Slack), on-call runbook | Local loopback receiver verified only; no external observability stack or on-call staff. | `I7`, approved SLO/alert thresholds & escalation. | 2–3 days | Configure scrape token, `OTEL_EXPORTER_OTLP_ENDPOINT`, and `ALERT_WEBHOOK_URL` in staging; trigger synthetic 5xx/429 spike and verify page receipt. |
| 13 | Centralized immutable WORM log sink/SIEM, NTP clock sync, approved retention schedule | Local rotating files (`0o700`/`0o600`) live on single host disk; retention duration needs legal review. | `I7`, `L3` (e.g., CERT-In 180-day applicability). | 1–2 days | Ship JSON logs to immutable sink (e.g., S3 Object Lock); verify `scripts/verify_audit_chain.py`, read-only RBAC, and NTP drift alarm. |
| 14 | Sustained isolated staging load test (real TLS/network/Redis/DB) + field RUM/INP percentiles | `benchmark_suite.py` uses loopback ASGI TestClient; single Chrome lab probe is not field INP. | Staging stack (`I1–I5`), k6/Locust load run, RUM. | 1–2 days | Run k6 scenario over TLS against staging replicas; record p50/p95/p99, DB pool/Redis latency, RSS, and post-launch field INP/LCP/CLS. |
| 15 | Manual screen-reader transcripts (NVDA/VoiceOver/TalkBack), forced-colors/High Contrast, 400% zoom reflow | Automated axe checks pass across 3 engines, but cannot substitute assistive-tech human audits. | Real AT operators + qualified accessibility reviewer (`remaining-human-actions.md` §3.2). | 1–2 days | Execute §3.2 checklist across all 11 views + 4 policy pages; record transcripts, focus order, `aria-live` counters, and reviewer sign-off. |
| 16 | Physical iOS Safari, Android Chrome, tablet, virtual-keyboard, notch, pinch-zoom testing | Only desktop-engine emulation ran (`17` widths + Chrome `390×844` touch). | Real phones/tablets (`remaining-human-actions.md` §3.2). | 0.5–1 day | Test production build (`next build --webpack && next start`) on physical iPhone/Android/tablet per §3.2 matrix; log screenshots & defects. |
| 17 | Off-site encrypted Object Lock storage, KMS/HSM key custody, scheduled cron, approved RPO/RTO | Drills ran on local temp dirs with synthetic DBs and placeholder policy. | `I8`, `I4`, `L5` (operator RPO/RTO sign-off). | 1–2 days | Schedule `backup_manager` job writing to Object Lock bucket with KMS key; run quarterly isolated restore measuring RTO/RPO vs `L5`. |
| 18 | Hosted blue/green or canary traffic rollback, container digest rollback, release-manager authority | Only local `1c51b11` Ledger v1 and local AI checkpoint rollback drills ran. | Staging/prod orchestrator + release manager policy. | 1 day | Deploy digest N, shift traffic to N+1, verify failure trigger rolls back to N without DB incompatibility; log measured rollback duration. |
| 19 | Independent qualified peer code review & formal PR sign-off | All Phase 5C + 5D reviews are author self-reviews. | Non-author senior engineer reviewing diff. | 0.5–1 day | Open PR (after push authorization), assign independent reviewer covering auth/tenant/crypto/DB/AI/privacy, close all High/Critical notes. |
| 20 | Container scan, SAST (`bandit`/`semgrep`), DAST (OWASP ZAP), independent third-party pentest | Missing `docker`/`trivy`/`bandit`/`semgrep` locally; no authorized external pentest performed. | `I6`, independent security assessor against staging. | 3–10 days | Run Trivy + Semgrep/Bandit in CI, OWASP ZAP baseline/full against staging, and commission external pentest; verify zero open Critical/High findings. |

---

## 6. Performance Comparison (Phase 5B.4 vs. 5C vs. 5D)

Sources: [performance-report.md](performance-report.md), [performance-benchmark.json](../../artifacts/phase-5d/performance-benchmark.json), [browser-verification.txt](../../artifacts/phase-5d/browser-verification.txt).

### 6.1 Backend Lab Benchmarks (Loopback ASGI `TestClient`)

| Metric | Phase 5C | Phase 5D (`benchmark_suite.py`) | Delta / Observation |
| :--- | ---: | ---: | :--- |
| Throughput (timed calls/s) | 10.88 | **16.30** | Faster uncontended run (5C overlapped other jobs). |
| Peak Python traced bytes | 37,993,377 | **35,560,950** | −6.4% traced Python heap (excludes native/browser). |
| Single outage p50 / p95 / p99 (ms) | 86.37 / 191.30 / 191.30 | **110.76 / 187.03 / 187.03** | Within 500 ms lab p95 budget. |
| Multi 2 / 3 / 4 outages p95 (ms) | — | **220.48 / 200.20 / 195.22** | `0` errors, `0` 429s. |
| Offline AI investigation p50 / p95 (ms) | 273.92 / 690.57 | **362.76 / 612.84** | Within 1500 ms lab p95 budget. |
| Concurrent 2 / 4 / 8 p95 (ms) | 2-client: 230.80 | **161.61 / 323.21 / 329.18** | `concurrent_8`: `16/32` cleanly gated with `429` (4-active cap), `0` 5xx. |
| SQLite `Ledger` ready p50 / p95 / p99 (ms) | 0.01 / 0.02 / 0.13 | **0.02 / 0.05 / 0.08** | Sub-millisecond. |
| `TenantStore` lookup p50 / p95 / p99 (ms) | — | **0.03 / 0.04 / 0.12** | Sub-millisecond. |
| Synthetic scaling (80 / 160 / 320 rows, VERIFIED edges) | 80-row boundary: 108.2 ms | **38.44 / 94.42 / 178.33 ms** | `108n/166e` (`impact 56`), `208n/326e` (`109`), `408n/646e` (`216`). |
| Wall / CPU seconds | — / 10.438 | **16.928 / 16.562** | Wider benchmark workload (`250+` timed ops). |

### 6.2 Browser Lab Probe (Single Uncontended Samples — Not Field Percentiles)

| Probe | 5B.4 (Chrome) | 5C (Chrome, init / rerun) | 5D (Chrome) | 5D (Firefox) | 5D (WebKit) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| LCP candidate (ms) | 200 | 244 / 208 | **440** | — | — |
| CLS observation | 0.04273 | 0.04475 / 0.04475 | **0.04475** | — | — |
| FCP (ms) | 56 | 64 / — | **100** | — | — |
| Graph visible (ms) | 277.3 | 327.1 / 282.6 | **593.7** | — | — |
| Observed JS (bytes) | 274,539 | 271,111 / — | **271,111** | — | — |
| Contact timing (ms) | 45 | 46 / — | **64** | **138** | **135** |
| Simulation → counters (ms) | 48 | 61 / — | **115** | **129** | **139** |
| Simulation → full cascade (ms) | 1947 | 1964 / 1965 | **2033** | **2062** | **2118** |

JS payload (`271,111 B`) and CLS (`0.04475`) are identical to Phase 5C; LCP (`440 ms`), graph visible (`593.7 ms`), and counters (`115 ms`) were slower on the single cold clean-checkout sample (still well below `2.5 s` LCP and `0.1` CLS targets). A single sample cannot establish root cause or field percentile regressions; multi-sample staging telemetry (`I7`) is tracked under check 14.

---

## 7. Backup, DR, and Rollback Timings (Stage 6)

Sources: [backup-dr-drill.json](../../artifacts/phase-5d/backup-dr-drill.json), [recovery-ledger.json](../../artifacts/phase-5d/recovery-ledger.json), [rollback-1c51b11.json](../../artifacts/phase-5d/rollback-1c51b11.json). All runs are **isolated local drills only**; production RPO/RTO remains `PENDING_OPERATOR_APPROVAL` (`L5`).

- `Ledger` v1 policy-driven backup: **`33.49 ms`**, restore: **`11.45 ms`** (`ledger_tamper_rejected: true`).
- `TenantStore` v1 policy-driven backup: **`28.00 ms`**, restore: **`80.88 ms`** (`tenant_isolation_verified: true`, `audit_chain_valid: true`, `retention_pruned_count: 1`).
- Standalone `recovery_drill.py` (`Ledger` v1): **`59.13 ms`** (`tampering_rejected: true`, `cascade_deleted: true`).
- Standalone `recovery_drill.py --rollback` (pinned release `1c51b111b966c58ffea03b9478e62a490c526a6a`): **`79.02 ms`** (`counts: [1, 1, 1]`, `tampering_rejected: true`, `cascade_deleted: true`).
- AI checkpoint rollback drill (`gfsrt-73 ↔ gfsrt-41`): **`16.87 ms`** (`checksums_verified: true`, `tamper_rejected: true`, `runtime_gate_unchanged: true`, `neural_enabled_in_app: false`).

Keeping `TenantStore` in a separate `institutional.sqlite3` v1 database preserved 100% `Ledger` v1 rollback compatibility with `1c51b11`.

---

## 8. AI System Verification Summary (Stage 7)

Full matrix in [ai-capability-matrix.md](ai-capability-matrix.md).
- **6/6 Oracle checkpoints verified** in `.venv-oracle` (SHA-256 match, deterministic `105` predictions, cold `mlp-17` load `5363.74 ms`, warm loads `2.06–14.0 ms`, inference `30.24–181.36 ms`).
- **NO-GO retained** for Oracle GFSRT neural ranking (`test`: `0.7188` vs pruning `1.0000`, `−0.2812`, `1.212×`; `regional`: `0.7083` vs `1.0000`, `−0.2917`, `1.355×`; `incomplete`: `0.2500` vs `0.3958`, `−0.1458`, `1.295×`). Deterministic backup-aware pruning remains default.
- **Cortex & Mirror:** `9/9` Cortex cases (`25` resolved evidence refs, `OFFLINE_DETERMINISTIC` / `FALLBACK_DETERMINISTIC`, intentional `REJECTED` & `BUDGET_EXHAUSTED`) and `9/9` controlled Mirror fault cases passed ([cortex-cases.json](../../artifacts/phase-5d/cortex-cases.json), [mirror-cases.json](../../artifacts/phase-5d/mirror-cases.json)).
- **Live Gemini API:** **NOT RUN** (no authorized credentials/testing environment); fallback behavior verified via fault injection.
- **NetworkX warning fixed at source:** replaced `nx.weisfeiler_lehman_graph_hash` in `tests/unit/test_oracle.py` with `_directed_wl_hash()` (blake2b, directed in/out edges) → **`0` warnings** across both pytest suites.

---

## 9. Privacy, Licensing, and Quality Review Summary (Stages 9–10)

- **Privacy & notices:** Updated `frontend/src/pages/[policy].tsx` to accurately describe optional institutional OIDC tenant-scoped store, export, deletion, and retention while preserving Draft status pending legal counsel (`L1–L3`). Updated `THIRD_PARTY_NOTICES.md` with model, dataset, asset, and SPDX summary.
- **Stage 10 independent-style self-review** *(NOT professional third-party security certification or independent peer review)*:
  - **Fixed (High):** Silent tenant reactivation in `TenantStore.register_tenant()` (`ON CONFLICT DO UPDATE SET status='active'`) → now raises `PermissionError` → HTTP `403` + denied audit record.
  - **Fixed (Medium):** Duplicate `ledger.close()` in `backend/app/main.py` shutdown; `oracle.investigation` failing to forward `http_request` to `cortex.run`; `OIDCConfig.min_refresh_interval_seconds` hardcoded for tests; Redis mock thread `WinError 10038` teardown race in `test_security_5d.py`.
  - **Fixed (Low):** `detect-secrets` false positives on `"vault"`/`"file"` enum literals in `backend/app/config.py` (narrow line-level `# pragma: allowlist secret`).
  - **Known accepted/deferred limitations:** Single-worker prototype SQLite backend; Docker/Trivy/SAST/DAST unavailable locally; no physical-device AT transcripts; no independent reviewer yet; legacy stub adapters (`openai_provider.py`, `anthropic_provider.py`) remain unused and unwired.

---

## 10. Authorization & Stop Boundary

- Branch `feat/phase-5d-production-readiness` has **not** been pushed, merged, or deployed.
- Phase 6 has **not** been started.
- Next steps require human authorization (`git push` / PR review, recording the hackathon video with `python scripts/demo.py --recording`, and clearing items in [remaining-human-actions.md](remaining-human-actions.md) prior to any staging/public/bank deployment).
