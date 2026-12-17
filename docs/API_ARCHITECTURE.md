# Phase 5B.1 · gateway updates

The original HTTP sequence below still applies. The current server adds the following behavior.

- POST /api/v1/simulate/kill, /simulate/mitigate and /scenarios/{id}/run support an optional Idempotency-Key header of 1–96 ASCII letters, digits, dots, underscores or hyphens. A matching token, tool, snapshot and validated input replay the retained result. Reusing a key with a different payload returns 409. After eviction or dataset replacement it is a new request. Use opaque random keys. Investigations and experiments have no automatic retry.
- GET /api/v1/intelligence/runs/{id}/events accepts offset and limit, defaulting to 0 and 100. The upper page size is 100. These are completed events.
- DELETE /api/v1/sessions/current revokes the supplied session and returns 204. A valid unexpired synthetic session can resume after a restart by sending its original bearer. Neither the browser nor the database retains a plaintext bearer for recovery.
- GET /health provides graph liveness. GET /ready checks the configured ledger and installed fixtures, returning 503 if unavailable. Schema v1 initializes automatically. A newer schema fails closed. See [storage](BACKEND_MATURITY_AUDIT.md).
- Gateway errors provide code, detail and request_id. Match the generated ID to X-Request-ID in response headers and structured application logs. Browser preflight is handled separately. See /docs for operation schemas.

## Original Phase 3 HTTP workflow


FastAPI in backend/api/gateway.py translates HTTP requests to backend/services/gateway.py. The service resolves session state and calls the Phase 2 engine on immutable snapshots. No model, external database or network lookup participates.

Use /docs for schemas. Under /api/v1 start with POST /sessions?dataset_id=register-v1. Send the returned access_token as Authorization: Bearer <token> on subsequent requests. GET /system/capabilities and GET /scenarios are public discovery routes.

1. GET /graph and retain snapshot_hash. GET /risk/summary, /risk/spof, /risk/common-mode and /risk/concentration inspect this dataset. POST /risk/minimal-failure-sets accepts {"id":"service:demo:upi"} on complete-v2.
2. POST /scenarios/shared_tsp_outage/run on register-v1. Alternatively POST /simulate/kill with {"failed_dependency_ids":["region:shared"]} on complete-v2. Include snapshot_hash to reject stale selections. Optional duration_hours is scenario context.
3. POST /simulate/mitigate with {"failed_dependency_ids":["region:shared"],"provider_id":"vendor:independent","service_instance_id":"service:demo:upi","readiness":"READY"} on complete-v2. Only one hypothetical backup is exposed.
4. GET /simulations/{simulation_id}, /evidence/{evidence_id} and /report?simulation_id=<id>&format=html. JSON is the default report format.

Local POST /register/upload accepts raw UTF-8 text/csv with headers or application/json with an array or records wrapper. Supply institution, service, vendor, vendor_category, criticality 1–5 and optional hosting_region and sub_vendor. One row per institution/service. Success replaces the caller's dataset and clears runs. Legacy concentration moved to /risk/legacy/concentration in local mode.
