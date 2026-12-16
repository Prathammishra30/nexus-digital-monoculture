# Common-Mode Failure Detection

## Problem

Two vendors can appear diverse while their availability depends on the same
upstream provider, sub-vendor, cloud provider, or region. Vendor count alone
therefore does not establish resilience.

```text
service -> Vendor A -> Infrastructure C
        -> Vendor B -> Infrastructure C
```

If `Vendor A` and `Vendor B` are a ready `ANY_OF` group, a failure of
`Infrastructure C` can disable both alternatives under the declared model.

## Exact detection method

For every explicit alternative group, the engine:

1. Identifies primary and candidate backup provider paths.
2. Computes declared upstream ancestors under bounded, acyclic traversal.
3. Intersects those stable identifier sets.
4. Runs exact simulation for each common upstream candidate.
5. Returns a common-mode finding only when that simulation disables the
   service under the stated semantics.

Each finding names the service instance, primary and backup providers, shared
upstream entity, paths from both providers, evidence IDs, readiness states,
exact consequence, and known limitations.

The final simulation is essential. A shared ancestor is not automatically a
single point of failure: a viable alternative path might preserve a provider,
an edge might be metadata rather than availability semantics, or evidence may
be incomplete. In those cases NEXUS reports shared evidence or indeterminacy,
not a false outage conclusion.

## Negative cases

The engine must not report a verified common-mode outage when alternatives have
no shared declared upstream dependency, share only metadata, retain an
independent required upstream path, or lack enough evidence/readiness to
establish availability semantics. Unknown or inferred edges remain data-quality
limitations instead of verified common-mode evidence.

## Mitigation guardrail

Adding a different direct vendor is hypothetical only when it is placed in an
explicit `ANY_OF` group and marked `READY` in the model. Before claiming an
improvement, the engine replays the original scenario and checks shared
upstreams. A correlated backup may improve a direct-vendor failure but fail to
improve a region or upstream failure; multi-scenario comparison retains both
outcomes.

## Limits and safety

Ancestor traversal, paths, candidate comparisons, and simulation counts are
bounded. The engine uses supplied snapshot data only; it does not scan
providers, infer real vendor architecture, or contact third parties. A
dependency graph is neither a validated end-to-end data-flow map nor evidence
of regulatory compliance.

## Verification

Phase 2 uses independent positive and negative synthetic fixtures for
correlated backups, independent backups, and alternative upstream paths.
Actual test results are recorded in `docs/PHASE_2_VERIFICATION.md` after
execution rather than asserted here in advance.
