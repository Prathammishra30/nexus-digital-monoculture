# Browser and FastAPI contracts

The client in frontend/src/services/api.ts mirrors the gateway, Cortex, Mirror and Oracle routes. Inspect /docs and /openapi.json on the running backend for authoritative schemas. Some response types are maintained manually because endpoints return dictionaries. Runtime checks cover response transport, selected shapes, IDs and snapshot consistency. They do not exhaustively validate every nested field. The error boundary offers a fresh session if rendering fails.

## Routing

The base path is `NEXT_PUBLIC_API_URL` at build time or same-origin `/api/v1`. Include the API prefix. The Python launcher supplies the loopback URL and explicit origins for the selected ports unless already configured. Next production builds require an appropriate environment value or a same-origin proxy. A public value is readable by every browser. Keep secrets on the server.

| Calls relative to /api/v1 | Source and use |
| --- | --- |
| POST sessions?dataset_id=register-v1 | New 900-second demo bearer held by a single client instance |
| GET system/capabilities, scenarios | Upload availability, connection check and declared scenario target |
| GET register/sample.csv | Fixed synthetic repository file with attachment disposition |
| POST register/upload | Raw CSV or JSON array in a new local session. Failed validation leaves current data intact |
| GET graph | Snapshot, source classification, nodes, edges and evidence. Reused across pages |
| GET risk/summary, risk/concentration, risk/common-mode | Institution counts, service count, SPOFs, direct critical allocations, HHI and shared paths |
| POST simulate/kill | One selected dependency ID in failed_dependency_ids, duration_hours and current snapshot_hash |
| POST scenarios/independent_backup_mitigation/run | Empty JSON in an isolated complete-v2 session. Read common-mode paths and baseline graph in that session |
| POST intelligence/investigate | Bounded question. Render returned mode, status, claims, evidence IDs, rejected items, limitations and ordered events |
| GET mirror/dependencies, mirror/providers, mirror/metrics, mirror/capabilities | Relationships, classifications, provider observations and capability state |
| POST mirror/experiments/{id}/run | Empty object for provider, verifier, telemetry or Oracle availability experiment. Use baseline, fault and comparison from this trial |
| GET oracle/model-card, oracle/benchmarks, oracle/status | Local manifest totals, checkpoint metadata, histories, comparison splits and deployment eligibility |
| POST oracle/investigate | Server-defined bounded search. Show evaluated and unexplored pairs with exact outcomes |
| GET report?simulation_id=… | JSON report and regulatory mapping. Download with format=html or format=json from the client that ran that simulation |

## Interpreting numbers

The UI counts typed nodes, distinct identifiers and evidence statuses, sums returned institution critical counts and formats engine values. It has no independent outage algorithm. A direct critical allocation tuple is [assigned services, qualifying services, percentage]. In the sample eight vendors supply services directly and four are upstream. HHI uses squared percentage shares of verified primary service allocations on the 0 to 10,000 scale. A region observation with unknown dependency semantics remains unknown. No concentration threshold implies a regulatory rating.

The fixed backup scenario tests a ready provider in a different region on a separate graph. Do not extrapolate its impact reduction to the 25-bank register. Reports follow the selected simulation and its snapshot. The backend loads config/regulatory_map.json. The client renders the returned reference, applicability, source URL, verification metadata and limitations. Dependency records alone cannot establish full data flows or compliance.

## Failure handling

Clients send bearer headers only after session creation, omit browser credentials, decline redirects and request uncached responses. Each fetch uses an abort signal and a 12-second deadline. Only explicit actions resubmit mutations. Cancellation discards stale results and cannot undo work already accepted by the server. Error messages use local status descriptions. The gateway can return 401 for expiration, 403 for missing permission, 404 for an inaccessible record, 409 for snapshot mismatch, 413 for body size, 422 for malformed input and 429 for resource limits. A session reset discards visible results. Temporary backend sessions expire independently.
