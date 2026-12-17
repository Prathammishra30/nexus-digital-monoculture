# Engineering Decisions

The Phase 1.5 plan is retained below. The operational decisions for the
Phase 2 library are recorded in DEC-010.

## Decision standard

Before a major feature is built, it must answer all of these questions:

1. What real problem does it solve, and is a simpler deterministic algorithm enough?
2. Why is AI required, if at all?
3. What evidence grounds the output and how can it be evaluated?
4. What happens when an AI provider is unavailable or input evidence is incomplete?
5. How does it handle malicious instructions and independent challenge?
6. Does it increase NEXUS's own concentration risk, and can it finish before the deadline?

An unmet answer means defer, narrow, or reject the feature.

## DEC-001 — Exact counterfactual analysis precedes AI

**Decision:** Adopt in Phase 2.

- **Problem / simpler method:** The demo needs exact affected institutions,
  services, HHI, SPOF, and mitigation changes. Deterministic graph traversal
  and arithmetic solve this directly; an LLM must not calculate them.
- **AI need:** None for truth calculation. Later AI may turn a structured user
  request into a typed request or narrate validated output.
- **Evidence / evaluation:** Each result must include a snapshot hash, evidence
  IDs, target IDs, formula denominator, and replayable unit test fixture.
- **Provider loss / incomplete input:** Offline engine remains available. Missing
  dependency semantics return a conditional/unknown result, not a guarantee.
- **Adversarial / challenger:** Reject unknown IDs and malformed requests;
  Challenger independently checks counts, paths, and shared backups.
- **Monoculture / deadline:** Reduces reliance on a single model provider and is
  feasible inside the first development day. No artificial risk score or
  probability is permitted.

## DEC-002 — Dependency semantics are explicit AND/OR groups

**Decision:** Adopt in Phase 2.

- **Problem / simpler method:** A raw edge list cannot distinguish required
  dependencies from alternatives. A small `ALL_OF` / `ANY_OF` group model is
  simpler and more auditable than probabilistic inference.
- **AI need:** None. AI suggestions remain unverified candidates.
- **Evidence / evaluation:** The group must cite the register/evidence record,
  readiness state, and upstream chain. Tests cover independent, correlated, and
  unknown backups.
- **Provider loss / incomplete input:** No model is needed. Unknown group
  membership makes the answer conditional.
- **Adversarial / challenger:** A deterministic checker traverses the candidate
  backup's upstream dependencies and regions before calling it independent.
- **Monoculture / deadline:** Makes the core claim defensible and prevents a
  flashy but wrong mitigation demo; it is mandatory before any UI animation.

## DEC-003 — Snapshot hashes and provenance are non-negotiable

**Decision:** Adopt in Phase 2.

- **Problem / simpler method:** Mutable in-memory state makes an investigation
  irreproducible. Canonical JSON plus SHA-256 is sufficient; no blockchain or
  database is required.
- **AI need:** None.
- **Evidence / evaluation:** Stable serialisation tests prove identical graphs
  yield identical hashes; every edge stores source and verification status.
- **Provider loss / incomplete input:** Irrelevant to hashing; unknown evidence
  remains marked unknown in the snapshot.
- **Adversarial / challenger:** A validator rejects results whose snapshot or
  evidence IDs do not match the tool input.
- **Monoculture / deadline:** Avoids dependency on external telemetry/storage
  and is small enough for the first implementation day.

## DEC-004 — Aegis is a deterministic policy gate, not a second LLM

**Decision:** Adopt in Phase 4A.

- **Problem / simpler method:** Agent tools need authorization, schema, scope,
  and budget enforcement. Pure Python policy checks are simpler and reliable.
- **AI need:** None for the gate; a future planner may request a tool but cannot
  override a deny result.
- **Evidence / evaluation:** Log a structured allow/deny reason, actor/tool,
  snapshot, budget, and validated argument IDs. Test every denied path.
- **Provider loss / incomplete input:** The offline policy and deterministic
  workflow work without a provider; incomplete evidence narrows tool output.
- **Adversarial / challenger:** Treat all input as data, allow only approved
  tools, and run final claims through the independent validator.
- **Monoculture / deadline:** Prevents dangerous agent overreach and can be
  built without external services or model coupling.

## DEC-005 — Cortex is bounded orchestration, not autonomous analysis

**Decision:** Adopt after the exact API workflow in Phase 4A.

- **Problem / simpler method:** A fixed deterministic flow is sufficient for
  the demo's common investigations. An optional planner adds natural-language
  convenience only if it improves usability.
- **AI need:** A model may help route a bounded intent and narrate evidence;
  it is not required for calculations or final factual claims.
- **Evidence / evaluation:** Typed state, maximum steps/tool calls/timeouts,
  action summaries, and scenario completion tests determine value.
- **Provider loss / incomplete input:** Fall back to structured offline intents
  and template reports; label the execution mode visibly.
- **Adversarial / challenger:** LangGraph nodes receive least-privilege tool
  adapters; Aegis validates each invocation; Challenger verifies outcomes.
- **Monoculture / deadline:** Multiple named agents do not equal multiple
  independent models. Use one provider-agnostic adapter and do not claim
  autonomy; defer extra agent personas if they do not improve the demo.

## DEC-006 — Mirror must measure real fallback behavior

**Decision:** Adopt in Phase 4B.

- **Problem / simpler method:** NEXUS itself depends on tools/models. A local
  trace ledger and an AI dependency graph are enough to demonstrate whether a
  provider outage actually preserves core work.
- **AI need:** None for tracing or fault injection.
- **Evidence / evaluation:** Trace IDs, spans, mode, measured latency, errors,
  retries, evidence IDs, and verification outcome are recorded from execution.
  Provider-failure tests verify an offline investigation still completes.
- **Provider loss / incomplete input:** This is the feature's primary case;
  external export is optional and off by default.
- **Adversarial / challenger:** Fault injection is isolated to the request and
  cannot disable a real provider; trace redaction removes secrets/raw records.
- **Monoculture / deadline:** Local conventions avoid a hosted telemetry
  dependency. Do not add LangSmith until data-export authorization exists.

## DEC-007 — Oracle is conditional experimental research

**Decision:** Defer until mandatory workflow passes; target Phase 4C only if time permits.

- **Problem / simpler method:** Degree and exact-engine ranking provide strong
  baselines. A learned ranker is justified only if it prioritizes investigation
  candidates better or faster on held-out topology families.
- **AI need:** This is the only planned learned component; it proposes
  candidates and never verifies a risk conclusion.
- **Evidence / evaluation:** Reproducible seeded synthetic graph generation,
  graph-level train/test split, trained weights/metadata, Recall@K, NDCG@K,
  baseline comparison, and measured CPU latency are required.
- **Provider loss / incomplete input:** Optional local inference; authoritative
  workflow does not require it. It does not invent missing evidence.
- **Adversarial / challenger:** Validate model output IDs against the current
  snapshot and run exact simulation before surfacing a result.
- **Monoculture / deadline:** PyTorch is optional. Random weights, fabricated
  metrics, or no measured advantage mean the feature is disabled and honestly
  labeled experimental.

## DEC-008 — No vector database, Neo4j requirement, or hosted telemetry in the MVP

**Decision:** Defer.

- **Problem / simpler method:** Local JSON/config retrieval and NetworkX meet
  the current synthetic demo needs. The graph is small and deterministic.
- **AI need:** None.
- **Evidence / evaluation:** Add heavier infrastructure only after profiling or
  retrieval tests show a concrete requirement.
- **Provider loss / incomplete input:** Local files and NetworkX keep the demo
  offline; unknowns remain explicit.
- **Adversarial / challenger:** Fewer networked services reduce attack surface
  and secret/telemetry leakage.
- **Monoculture / deadline:** This avoids new single points of failure and
  protects the five-day deadline.

## DEC-009 — Regulatory content is evidence retrieval, never compliance output

**Decision:** Adopt and preserve the existing map.

- **Problem / simpler method:** Product reports need traceable references.
  A local verified regulatory map and direct links are sufficient for the MVP.
- **AI need:** None. A model may format a report only from validated entries.
- **Evidence / evaluation:** Clause, source URL, applicability, verification
  date, evidence ID, product capability, and limitation must be present.
- **Provider loss / incomplete input:** Local retrieval remains available. If
  applicability is missing, show it as unknown and omit compliance conclusions.
- **Adversarial / challenger:** Validate claims against local evidence IDs and
  prohibit statements that a graph automatically proves a data-flow map or RBI
  compliance.
- **Monoculture / deadline:** Offline retrieval avoids a vector/database
  dependency and preserves a defensible, narrow claim.

## DEC-010 — Phase 2 challenges and safeguards

| Assumption challenged | Implementation decision |
| --- | --- |
| High degree implies high impact | SPOF analysis simulates each candidate and counts distinct institutions losing critical services. |
| Multiple suppliers give independence | Trace both upstream paths and simulate the shared failure. An alternative upstream may keep the service available. |
| Every edge is mandatory | Ownership provides context. Required edges combine with AND and named alternatives with OR. |
| A backup always works | Require explicit readiness and evaluate provider availability under the same failures. |
| Missing information establishes independence | Known gaps use UNKNOWN. An omitted edge cannot be discovered by this model. Leaf availability is conditional on the graph. |
| Criticality measures probability | Sum declared weights once per unavailable service. The threshold of four is configurable. |
| HHI measures outage probability | Count eligible direct primary assignments per category. Overlapping upstream exposures stay outside HHI. |
| Synthetic allocations represent a market | Label all examples SYNTHETIC. Only the internal trusted fixture path grants fixture-level verification. |
| Dependency paths validate data flows | Reported hosting stays unknown. No compliance finding follows from the graph. |
| Traversal constitutes AI | The simulator is deterministic. The AI graph is a synthetic test of reusable semantics. |
| An LLM can supply risk figures | Offline code produces the figures. Independent truth tables challenge the evaluator. |
| A mitigation always improves resilience | Replay each scenario separately, preserve negative deltas and withhold percentage claims when uncertainty changes. |

See [Phase 2 verification](PHASE_2_VERIFICATION.md) for observations and open checks.

## Phase 3 execution boundary

The demo needs repeatable evidence across requests. One gateway avoids divergent authorization between HTTP and later agents. The Phase 2 algorithm already supplies every numerical finding. Adding an AI service would add a dependency without improving verification. Offline HTTP replay challenges the result against known synthetic cases and verifies unchanged snapshots. A later challenger can re-run a scenario from its snapshot and compare evidence. Uploaded instructions have no tool authority. Missing dependencies remain indeterminate.

A separate stipulated fixture proves the backup mechanism without inventing readiness for the register. One in-memory worker keeps setup small and creates a known availability dependency. Restart loses sessions. This trade is acceptable for a recording, unsuitable for banking operations. Defer shared storage, identity federation and model calls until isolation and evidence checks can survive those changes.

## Phase 4A decisions

Use fixed specialist policies where graph operations are exact. An optional planner can classify wording, but cannot choose privileged arguments. The single-model benefit remains unmeasured. A shared cloud dependency is avoided by local parsing and template rendering. The additional graph runtime is justified here by explicit routing, replay and bounded rejection paths. The direct gateway remains faster for a known outage.

A new prompt cannot override scope or alter the baseline. State transitions and role allowlists are code. The challenger checks two actual paths and reruns the failure. The independent ownership check can disprove duplicate or inflated counts. Ambiguous matches and incomplete dependencies remain explicit. One attempt plus deterministic fallback bounds malformed output and provider failure. Search is restricted to the first eligible alternatives on a unique documented pair. See [evaluation](AI_EVALUATION.md) for the small sample and unresolved questions.

## Phase 4B

Trace success alone cannot authorize a claim. Compare retained deterministic results under Aegis. Lost telemetry leaves a visible gap. Model upstreams remain unknown. Shared workers depend on one gateway and one verifier regardless of role count. Offline parsing is narrower than flexible interpretation. Bound the planner to one attempt to avoid compounding SDK retries. The absence of live traffic evidence does not justify breaker thresholds or reliability scores. Self-inspection terminates at a single read-only projection. No agent can replace the verifier through HTTP. A separate capability graph avoids misusing institution-specific risk formulas.

## Phase 4C · prefer deterministic pruning

The [pair benchmark](ORACLE_EVALUATION.md) challenged attention with an MLP, deterministic structure and exhaustive labels. Simple reach alone missed backup interactions. A structural union improved ranking and pruning unaffected alternatives performed best on complete graphs. Attention added latency and lost to the MLP on NDCG. Both could exploit regularities in small, shallow synthetic graphs. Region concentration and tied labels limit generalization. Incomplete evidence produced missed high-impact combinations even after training. Exact simulation remains affordable for small graphs. Expose the shortlist as incomplete whenever the budget stops the search. Keep neural prioritization local and experimental to avoid adding a deployment dependency.

## Phase 5A · what would falsify a convincing demo?

| Challenge | Decision and check |
| --- | --- |
| Does animation prove an outage? | No. Match highlighted institution and path IDs to the exact response. Expose uncertainty and actual service lists. Catch a fabricated cascade by replaying without another request. |
| Can the UI determine whether a backup works? | Use an isolated counterfactual. Inspect original alternative groups and shared upstreams. Verify both impact values and keep the active register unchanged. |
| Why use AI here? | The browser needs no new AI. Cortex routes bounded questions. Aegis checks claims. Conditional and rejected claims retain their own status. A verifier failure must withhold numerical claims. |
| Can a second role or recorded event prove independent verification? | Show the actual Challenger results when provided, tool decisions and claim evidence. Mark replay as completed. The parties share infrastructure. Role count conveys no independence guarantee. |
| Does loss of a provider matter? | Compare actual controlled runs and identify degraded capabilities. Test unavailable verification, telemetry and ranking separately. Equal metrics establish no language equivalence. |
| Is neural ranking preferable? | Preserve Oracle NO-GO, show measured baselines alongside the model and show unexplored pairs. A bounded optimum is unproven. No new training or client inference. |
| What about malicious or incomplete inputs? | Render text only, preserve unknown relationships and restrict IDs and authority on the server. Test invalid files, stale snapshots, cross-session access, aborts and missing records. |
| Can we ship and evaluate this by freeze? | Keep Pages Router, local CSS, one graph library, typed fetch and SVG. This avoids a second state framework, chart service or external availability dependency. Validate a production browser workflow with real FastAPI and keep screenshots of only synthetic data. |

A successful build cannot substitute for an executed investigation. The [verification log](PHASE_5A_VERIFICATION.md) records local observations and the limits of those observations.

## Phase 5B.1 · replay and recovery

A presenter needs a completed simulation to survive a backend restart while the original session is active. A deterministic SQLite ledger provides transactions and evidence recovery without another service or AI provider. Store only bounded server-generated synthetic results, report inputs and traces. Reuse the graph engine and versioned research artifacts. Keep incomplete evidence conditional. No generated narrative, model intent or uploaded instruction can grant access. A stale writer conflicts and an unrecognized snapshot cannot resume. Existing credentials and gates remain mandatory after restart.

The [local evaluation](BACKEND_VERIFICATION.md) tests a real interpreter restart and challenges duplicate execution, leakage and rollback. A single database remains a local failure point. Critical writes fail closed if it is unavailable. One worker and one local file are appropriate to the screening workload. Distributed coordination is deferred until concurrency or availability requirements justify it.
