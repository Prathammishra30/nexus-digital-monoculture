# Research Basis and Claim Boundaries

**Reviewed:** 2026-12-15. This document separates external evidence from
NEXUS-specific hypotheses. A link is not a validation of NEXUS, and no source
below establishes regulatory compliance or product novelty.

## Primary and first-party sources

| Source | What it supports | Design implication | Boundary |
| :--- | :--- | :--- | :--- |
| [LangGraph repository](https://github.com/langchain-ai/langgraph) | LangGraph presents itself as a low-level framework for stateful agents. | Use a typed state graph only for bounded orchestration around deterministic tools. | Framework documentation does not show that agents are necessary for NEXUS or that a workflow is secure by default. |
| [LangGraph multi-agent workflows](https://www.langchain.com/blog/langgraph-multi-agent-workflows) | Focused actors can have separate tools/responsibilities and graph-state transitions. | Assign scoped Planner, Discovery, Risk, Mitigation, Regulatory, Challenger, and Mirror roles only when their tool boundaries are distinct. | The article describes patterns, not independently verified accuracy or safety. Named agents are not independent trained models. |
| [Graphormer paper](https://arxiv.org/abs/2106.05234) | Transformer graph representation improves when structural graph information is explicitly encoded. | Call Oracle graph-aware only if it consumes meaningful node-type and structural features/attention bias. | The paper is not a banking-risk model or evidence that a small NEXUS ranker will help. |
| [Microsoft Graphormer implementation](https://github.com/microsoft/Graphormer) | The referenced implementation is positioned as a deep-learning backbone for molecular modeling. | Use it as research inspiration, not a direct dependency or banking architecture. | It does not validate a production co-operative-bank implementation. |
| [FSB third-party risk toolkit](https://www.fsb.org/2023/12/final-report-on-enhancing-third-party-risk-management-and-oversight-a-toolkit-for-financial-institutions-and-financial-authorities-2/) | Financial institutions need tools around critical services, third-party relationships, supply chains, continuity, exit, concentration, and systemic dependencies. | Support explicit service/vendor/sub-vendor mapping and proportionate, evidence-grounded analysis. | The toolkit is not an implementation standard, a NEXUS endorsement, or a license to claim compliance. |
| [Interos product page](https://www.interos.ai/our-software) | A commercial vendor already markets AI-assisted multi-tier mapping/monitoring and concentration-related risk capabilities. | Do not claim NEXUS is the first platform of this type. Focus the demo differentiation hypothesis on evidence-attributed exact simulation plus offline-safe self-observability. | This is vendor marketing, not independent product validation or a feature comparison. |
| [LangSmith OpenTelemetry announcement](https://www.langchain.com/blog/opentelemetry-langsmith) | LangSmith can ingest OpenTelemetry-formatted traces through a hosted endpoint. | Use local OpenTelemetry-compatible trace conventions; make any hosted exporter opt-in. | Hosted tracing uses external credentials/data export and conflicts with an offline/confidential default. |
| [OWASP Top 10 for LLM Applications](https://owasp.org/projects/top-10-for-large-language-model-applications) | Prompt injection, insecure output handling, model denial of service, and excessive agency are material LLM/agent risks. | Put Aegis outside the model; validate inputs/outputs, restrict tools, and bound execution. | A checklist is not a security control without enforcement and tests. |
| [RBI/DoS/2026-27/437](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13616) | The official notification identifies the 31 July 2026 Directions and contains the relevant vendor-risk, data-flow, and SPOF clauses. | Preserve local regulatory evidence for ¶72(3), ¶79, and ¶131 in `config/regulatory_map.json`. | A dependency graph is not a complete data-flow map and NEXUS does not determine compliance. |

## Regulatory verification notes

The official RBI notice identifies *Reserve Bank of India (Urban Co-operative
Banks – Cybersecurity, Technology: Risk, Resilience and Assurance Framework)
Directions, 2026*, `RBI/DoS/2026-27/437`, dated 31 July 2026. The map was
checked against that notice on 2026-12-15.

| Clause | Verified narrow reading | NEXUS boundary |
| :--- | :--- | :--- |
| 72(3) | Vendor-risk assessment/controls address concentration risk and agreements should avoid single-vendor lock-in through appropriate exit clauses. | NEXUS can organize evidence for analysis; it does not assess contracts, controls, or compliance. |
| 79 | UCBs map end-to-end data flow involving UCBs, providers, customers, and interconnected nodes, including shared third-party infrastructure. | Register-derived topology is an input inventory, not a verified end-to-end data-flow map. |
| 131 | Level II requirements require avoiding single points of failure through contingent resources. | A simulated alternate is not proof that a bank has adequate contingent resources. |

RBI applicability depends on a UCB's level and facts. Reports must retain
applicability/limitation fields and direct users to verify the current source at
`rbi.org.in`.

## NEXUS hypotheses that require evaluation

These are product/research hypotheses, not established facts:

1. **Exact graph counterfactuals improve decision clarity.** Evaluate with
   replayable fixtures, numerical correctness tests, and visible limitations.
2. **A Challenger plus deterministic Aegis reduces unsupported claims versus
   an unguarded narrator.** Evaluate claim/evidence validity and completion
   rates under malformed, incomplete, and prompt-injected inputs.
3. **Mirror makes AI-provider resilience demonstrable.** Evaluate by isolated
   provider-failure injection and an observed fallback trace, not an animation.
4. **Oracle can improve candidate priority ranking.** Evaluate only after
   trained weights, graph-held-out test families, deterministic baselines,
   Recall@K/NDCG@K, and measured CPU latency exist.

If an evaluation does not support a hypothesis, label the capability
experimental or remove it from authoritative workflows. No training curve,
accuracy figure, parameter count, or novelty claim may be fabricated.

## Research implementation posture

- NetworkX and deterministic tests are the MVP foundation; Neo4j, vector
  retrieval, hosted observability, and external models are not prerequisites.
- PyTorch is an optional extra only. A random or unbenchmarked model is not
  production intelligence.
- LangGraph is a possible bounded orchestration library, not a reason to
  replace deterministic algorithms with agents.
- The public demo uses only synthetic data and local evidence. It does not scan
  external systems or upload bank data to research/telemetry services.
