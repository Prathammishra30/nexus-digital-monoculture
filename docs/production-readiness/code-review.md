# Self-review

Compared the branch to 1c51b11. Reviewed source, app configuration, workflows, typed route contracts, tests, documentation and generated evidence. No independent reviewer participated.

|Finding and severity|Location and effect|Resolution and proof|
|---|---|---|
|Critical for banks|backend/app/config.py allowed deployment-like environment labels with demo sessions|Refuse those configurations. test_readiness validates refusal. Real identity still required.|
|High|backend/api/cortex.py could select external planning for an upload workspace|Force offline selection. Regression uses real upload and observes provider selection.|
|High|Old compose exposed development services and fallback credentials|Remove embedded defaults and bind loopback. Replacement containers still require build and scan.|
|High|backend/services/ledger.py stores local synthetic state in plaintext|Restrict usage. Add schema and relationship verification and encrypted recovery exercise. Managed storage remains open.|
|Medium|frontend/src/pages/index.tsx had no revocation action|End session, restart, policy links and download controls. Playwright verifies response and storage.|
|Medium|frontend/next.config.mjs lacked enforced production script policy|Use external webpack runtime and restricted script sources. Verify production navigation.|
|Medium|backend/api/gateway.py lacked peer windows and distinct audit streams|Use bounded rolling history, retry header and normalized event allowlist. Test denials and log fields.|
|Low|workflow.spec.ts assumed Chromium console output across engines|Verify network outcomes plus engine-specific diagnostics.|

Kept graph algorithms, model registry and dependency versions unchanged. The optional settings fallback still duplicates some declarations. Validation is centralized. No broad refactor or removal of historical adapters. Browser operation can outlive navigation. A user may have to retry deletion or await expiry. The backend remains a one-worker prototype. Require independent review of deployment, authorization and release artifacts before hosting.
