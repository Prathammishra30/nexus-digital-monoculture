# Authorization matrix

|Actor|Allowed|Refusal or limitation|
|---|---|---|
|Anonymous|Health, readiness, discovery of public synthetic capabilities, sample, scenarios and session issuance|No protected graph, result or report access|
|Session owner|Scoped graph, simulation, investigation, experiment, report and revocation|Cannot retrieve another owner's private record by guessing IDs|
|Local evaluator|Fictional register import and local-mode legacy routes|Unverified data, no real client authorization|
|PUBLIC_DEMO|Server synthetic fixtures only|Upload refused, legacy router absent, offline planner, developer docs hidden|
|Cortex child|Subset of parent tool scopes, fixed budgets and snapshot|No elevation, uploaded text cannot grant permissions|
|Host operator|OS-level access to DB, files and console|No independent administrative role boundary in this prototype|

Source paths include backend/api/{gateway,cortex,mirror}.py and backend/services/gateway.py. Verify with test_maturity, test_readiness, test_cortex and workflow.spec.ts. The shared fixture deliberately shows all fictional institutions. No tenant separation within one upload is claimed.
