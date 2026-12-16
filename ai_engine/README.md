# AI Engine

The AI engine (`ai_engine`) is a provider-neutral semantic transformation layer.

Flow: raw artifact -> deterministic extraction -> task-routed model -> typed output -> schema/evidence/consistency validation -> confidence status -> canonical domain object (`nexus_domain`).

No API key is required for tests. Provider credentials must come from environment configuration and must never be logged or committed.
