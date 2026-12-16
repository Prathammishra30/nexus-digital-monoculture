# Reading Mirror

All paths below use /api/v1/mirror and session permissions investigation:read and mirror:read. Launch additionally requires mirror:experiment. Anonymous public demo sessions are synthetic capabilities, not production identity.

| GET path | UI contract |
| --- | --- |
| /dependencies | Typed nodes with stable IDs and provenance edges |
| /capabilities | Modeled status keyed by capability ID |
| /providers | Configured adapter state, observed Gemini requests, failures and fallback history |
| /metrics | Ordinary status and mode counts, latency samples in ms, tool and claim counts, separately labeled controlled run count |
| /traces/{trace_id} | Ordered completed spans with replay true. Use investigation_id as trace_id |
| /resilience | Modeled component impacts, observation references and controlled comparisons |

CONFIGURATION_ANALYSIS describes declarations. LIVE_OBSERVATION means ordinary execution, including offline runs. CONTROLLED_EXPERIMENT is excluded from ordinary health. The window is the last four ordinary investigations and last three comparisons per session. Expiry, upload, eviction or process restart can remove records. Missing latency is null. Missing spans do not imply zero errors.

Gemini defaults to NOT_CONFIGURED without local opt-in, model and key. CONFIGURED_UNTESTED indicates no retained calls. The most recent observed outcome can show HEALTHY_OBSERVED or DEGRADED_OBSERVED. A timeout is local evidence only. One attempt and deterministic fallback avoid retry amplification. No circuit breaker, active polling or second external provider is implemented.

Events use wall timestamps and monotonic durations. Parent spans contain child durations. Never sum nested times for elapsed duration. Usage and actual model version are recorded only when returned. Failed collection is explicit. No prompts, tokens used as credentials, or private reasoning belong in spans. External export and streaming remain disabled.
