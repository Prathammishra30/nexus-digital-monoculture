# Phase 3 HTTP workflow

FastAPI in backend/api/gateway.py translates HTTP requests to backend/services/gateway.py. The service resolves session state and calls the Phase 2 engine on immutable snapshots. No model, external database or network lookup participates.

Use /docs for schemas. Under /api/v1 start with POST /sessions?dataset_id=register-v1. Send the returned access_token as Authorization: Bearer <token> on subsequent requests. GET /system/capabilities and GET /scenarios are public discovery routes.

1. GET /graph and retain snapshot_hash. GET /risk/summary, /risk/spof, /risk/common-mode and /risk/concentration inspect this dataset. POST /risk/minimal-failure-sets accepts {"id":"service:demo:upi"} on complete-v2.
2. POST /scenarios/shared_tsp_outage/run on register-v1. Alternatively POST /simulate/kill with {"failed_dependency_ids":["region:shared"]} on complete-v2. Include snapshot_hash to reject stale selections. Optional duration_hours is scenario context.
3. POST /simulate/mitigate with {"failed_dependency_ids":["region:shared"],"provider_id":"vendor:independent","service_instance_id":"service:demo:upi","readiness":"READY"} on complete-v2. Only one hypothetical backup is exposed.
4. GET /simulations/{simulation_id}, /evidence/{evidence_id} and /report?simulation_id=<id>&format=html. JSON is the default report format.

Local POST /register/upload accepts raw UTF-8 text/csv with headers or application/json with an array or records wrapper. Supply institution, service, vendor, vendor_category, criticality 1–5 and optional hosting_region and sub_vendor. One row per institution/service. Success replaces the caller's dataset and clears runs. Legacy concentration moved to /risk/legacy/concentration in local mode.
