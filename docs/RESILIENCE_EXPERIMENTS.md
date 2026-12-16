# SYNTHETIC controlled experiments

Start with POST /api/v1/sessions?dataset_id=register-v1. Send the bearer token on every Mirror call. GET /api/v1/mirror/experiments lists the fixed cases. POST /api/v1/mirror/experiments/{experiment_id}/run with an empty body, then GET /api/v1/mirror/experiments/runs/{run_id}. No arbitrary arguments, provider URLs, prompts or injected code are accepted.

Both legs use the same Shared TSP C outage and immutable snapshot. TEST_PROVIDER is a controlled baseline even when Gemini credentials exist. No external disruption occurs. Six cases exercise fallback through timeout, authentication, rate limiting, transient failure, malformed intent and fabricated claims. An unauthorized upload proposal terminates before tools. The verifier case throws at the verification boundary. The collector case fails on the first write and suppresses further writes.

## Phase 5 example

Selected fields from an executed mirror_provider_failure comparison on register-v1 follow. ID-list metric names refer to counts here.

```json
{
  "status":"VERIFIED",
  "equal":true,
  "fault":{"affected_institution_ids":12,"critical_service_instance_ids":12,"indeterminate_service_instance_ids":38,"unavailable_service_instance_ids":12,"criticality_weighted_impact":60},
  "fallback":true,
  "observed_verification":true,
  "telemetry":"COMPLETE",
  "impacted":["language"]
}
```

For mirror_verifier_failure the fault result is FAILED with empty claims and comparison equality null. For mirror_telemetry_failure the result retains verified metrics, telemetry is DEGRADED and the event array is empty. Render null as unavailable for comparison. Display controlled labels on both legs. Compare structured metrics and units, never report text or random run IDs.

Limits are one concurrent experiment per process, four starts per session per minute and three retained comparisons. Each leg has a three-second cooperative budget inside the HTTP deadline. Only the original built-in fixture is eligible. A child inherits only dataset read, simulation, investigation read and evidence read scopes. It cannot launch nested experiments.
