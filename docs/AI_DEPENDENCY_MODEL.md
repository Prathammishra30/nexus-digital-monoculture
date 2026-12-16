# Capability dependency model

A fresh public session produced 27 nodes and 46 relationships, including nine capability nodes. Edges point from consumer to dependency. REQUIRES means all targets are necessary. ALTERNATIVE means any one route suffices. OBSERVES, INVOKES, VERIFIES, STORES, CONFIGURED_PROVIDER and OBSERVED_PROVIDER provide context without propagating failure. IDs and sources identify the manifest, configuration or trace/span pair. Component OBSERVED means incident runtime evidence exists. It does not certify component health.

| Capability | Required path or alternatives | Evidence and limit |
| --- | --- | --- |
| planning | Supervisor on LangGraph plus offline or Gemini | Planner events. Offline grammar is limited |
| language | Supervisor and Gemini | Flexible model interpretation remains indeterminate without evidence. Controlled fallback retains only limited grammar |
| retrieval | Discovery | Graph calls require a current dataset |
| simulation | Discovery, risk and engine | Modeled service failures only |
| mitigation | Discovery, risk, mitigation worker, challenger and engine | Scenario-specific READY assumption |
| regulatory | Regulatory worker | Local clause records only |
| verification | Validator and evidence store | Claim consistency within the model |
| report | Risk, discovery, validator, renderer, evidence and engine | Verified outage summary only |
| tracing | Local collector | Evidence of events only |

Workers share supervisor and LangChain registry paths. Registry calls require Aegis and gateway, which uses in-memory storage. Multiple roles share these failure paths. Gemini is the sole modeled external language route. Its cloud, region and upstream providers are UNKNOWN. No independence or traffic-share inference follows from configuration.

The capability table describes logical prerequisites in a running process. Components default to modeled availability except unknown external readiness. The failure analysis removes each component separately and lists unavailable capabilities. The controlled baseline stipulates a functioning adapter. A fallback can preserve planning while language becomes DEGRADED. The experiment models eight preserved capabilities for that case. Only the exercised investigation path has observed evidence. Banking-specific criticality, service ownership and HHI do not apply to these capabilities. The existing engine still computes every banking result.
