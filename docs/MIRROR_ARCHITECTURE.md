# Mirror · Phase 4B

Mirror answers which intelligence paths depend on the same component. It runs in one process alongside Cortex. No new database, cloud probe or telemetry account is required. Run `python -m scripts.gateway_smoke` to launch the synthetic HTTP demonstration.

## Boundaries

* ai_engine/mirror.py constructs a separate NetworkX multigraph from a reviewed declaration, the selected server adapter and retained ordinary spans. [Graph semantics](AI_DEPENDENCY_MODEL.md) explain the failure projection.
* ai_engine/experiments.py runs two real Cortex investigations with a controlled planner inside a temporary child session. Aegis checks both sets of claims before the child is discarded. The parent keeps the comparison, claims and trace snapshots. Temporary simulation IDs cannot be queried as ordinary parent simulations.
* Cortex routes self-resilience questions directly to the validator. Ask "Which intelligence capabilities depend on Aegis?" using the existing investigation endpoint. One scoped read produces the full impact table, retained timing evidence and controlled comparisons. Aegis checks the exact projection and reconciles IDs, span values and fallback counts against retained records. No planner can schedule an experiment. A self-read observes the preceding window and cannot launch another investigation.
* backend/api/mirror.py binds the [read API](AI_OBSERVABILITY.md) and [controlled writes](RESILIENCE_EXPERIMENTS.md) to gateway authorization. The process keeps no durable trace history.

## Research boundary

[LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) provides execution state and replay concepts. [LangSmith](https://docs.langchain.com/langsmith/online-evaluations-llm-as-judge) already supports online evaluation of traces. [OpenInference](https://github.com/Arize-ai/openinference) instruments AI frameworks. [OpenTelemetry traces](https://opentelemetry.io/docs/concepts/signals/traces/), [metrics](https://opentelemetry.io/docs/concepts/signals/metrics/) and [GenAI conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/) inform our local records. We make no exporter compatibility claim.

[Principles of Chaos Engineering](https://principlesofchaos.org/) motivates defining an observable steady state and testing controlled perturbations. We restrict this prototype to synthetic adapter failures. [OWASP GenAI](https://genai.owasp.org/) informs isolation of untrusted model instructions from execution permissions.

Our hypothesis is that combining the bank graph with a separate model of the investigator's own dependencies helps users distinguish preserved numerical findings from degraded capabilities. The controlled cases establish feasibility only. They establish neither novelty nor production reliability.
