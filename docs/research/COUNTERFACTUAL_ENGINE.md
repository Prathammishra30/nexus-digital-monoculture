# Counterfactual Resilience Engine

## Scope

The Counterfactual Resilience Engine is a deterministic library for a declared
dependency graph. It answers what follows from a specified failure scenario in
a fixed snapshot. It does not estimate failure probability, financial loss,
recovery time, or real-world operational success.

The same model accepts banking and future AI-dependency fixtures. Those are
inputs to one semantics-preserving engine, not separate risk engines.

## Inputs and algorithm

A request contains an immutable snapshot and SHA-256 identity, validated failed
IDs, optional duration metadata, a critical-service threshold, and bounded
computation limits. Duration is never converted into a loss forecast.

The evaluator:

1. Validates requested IDs, graph bounds, and cycle-free availability paths.
2. Marks explicit failures unavailable.
3. Resolves declared consumer-to-provider relationships with documented AND/OR
   semantics.
4. Maps unavailable service instances to owning institutions without double
   counting either identity.
5. Records bounded ordered dependency paths and evidence IDs.
6. Sums declared criticality once per unavailable service instance.

A service is critical when its declared criticality meets the configured
threshold (prototype default: 4 of 5). Incomplete evidence returns an explicit
indeterminate finding rather than an invented answer.

## Result contract

An authoritative result includes a simulation ID, snapshot hash, failed IDs,
affected institutions, unavailable and indeterminate service IDs, affected
providers, critical-service IDs, criticality-weighted impact, dependency-path
evidence, assumptions, evidence references, completeness limits, and execution
limits. Semantic result identity excludes timestamp and timing telemetry, so
identical inputs have identical semantic outputs.

## Counterfactual mitigation

A mitigation is a hypothetical graph edit, never a claim that a bank has
deployed a control. The engine validates the edit, builds an isolated modified
snapshot, runs the same scenario on baseline and modified graphs, and compares
deduplicated institutions, services, and weighted impact. It also checks shared
upstream paths and backup readiness.

Absolute impact reduction is `baseline_impact - modified_impact`. Percentage
reduction is reported only when baseline impact is non-zero. A different vendor
label earns no resilience credit if the backup shares the failed required
upstream dependency.

## Bounded minimal failure sets

For a selected critical service, the engine evaluates singleton ancestors then
combinations through a configurable cardinality (default 2). It reports a set
only when exact simulation makes the service unavailable and every proper
subset does not. Candidate, simulation, path, and runtime limits are returned,
so the result asserts minimality only within the searched space.

## Complexity and safety

Acyclic availability evaluation is linear in relevant nodes and edges, aside
from bounded path enumeration. Combination search is restricted to relevant
ancestors and configured limits. The engine makes no network calls, executes no
register text, and does not mutate its input graph.

## Limitations and verification

The engine only reasons about declared and evidenced dependencies. It does not
model traffic volume, capacity, recovery, or an exhaustive real-world topology.
Reported location metadata alone cannot prove a regional outage path. API
authorization and tenant isolation remain later-phase work.

Actual test, benchmark, and acceptance-demo results belong in
`docs/PHASE_2_VERIFICATION.md` after execution; this design document does not
claim them in advance.
