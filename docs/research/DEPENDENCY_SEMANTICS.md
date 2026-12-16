# Dependency Semantics

## Purpose and boundary

NEXUS models a declared dependency graph for deterministic what-if analysis. It
does not discover dependencies, prove a complete end-to-end data-flow map, or
establish that a real failover will work. A result is conditional on the
snapshot, its evidence, and the stated scenario.

Edges point from a **consumer** to a **provider**. For example, a service can
depend on a vendor, and a vendor can depend on a sub-vendor or region. An
institution's `OFFERS_SERVICE` edge is ownership context, not an availability
dependency.

## Evidence and provenance

Nodes and relationships carry stable identifiers, source references, a
provenance classification, and a verification status. The supported provenance
classes are `DECLARED`, `OBSERVED`, `INFERRED`, `SYNTHETIC`, and `UNKNOWN`.
They answer where a fact came from; they do not turn an inferred fact into an
observed one.

`VERIFIED`, `UNVERIFIED`, and `UNKNOWN` answer whether the particular modelled
fact has been checked for its stated use. A synthetic fixture may be verified
within that fixture while still saying nothing about a real bank or vendor.
Relationships with inferred or unknown semantics are not silently elevated to
authoritative availability evidence.

## AND / OR model

For a consumer `c`, required dependency groups are combined with AND:

```text
available(c) = AND(available(group_1), ..., available(group_n))
```

A single mandatory relationship is a one-member `ALL_OF` group. Every ready,
available member of an `ALL_OF` group is required.

An explicitly named alternative group is `ANY_OF`:

```text
available(any_of_group) = OR(usable(member_1), ..., usable(member_n))
```

An alternative is usable only when its edge is declared `READY`, its provider
is available under the same scenario, and its relationship is sufficiently
verified for the requested conclusion. Merely adding another vendor edge does
not create an alternative group or a working backup.

Groups are independent only when the declared upstream paths support that
conclusion. If both alternatives depend on a failed upstream provider, neither
is usable. NEXUS reports that as a common-mode finding rather than claiming
resilience.

## Three-valued availability

The simulator returns one of the following values for each evaluated node:

| State | Meaning |
| :--- | :--- |
| `AVAILABLE` | Available in the declared, sufficiently verified model under this scenario. |
| `UNAVAILABLE` | The failure scenario or a required declared dependency makes it unavailable in the model. |
| `INDETERMINATE` | The graph lacks adequate semantics, verification, or ready-backup evidence for a guaranteed result. |

`UNAVAILABLE` takes precedence over `INDETERMINATE` for an AND requirement:
one known failed required dependency is enough to establish that the consumer
is unavailable in the declared model. For an OR group, one ready and available
alternative establishes availability; otherwise an unknown candidate or
readiness state yields `INDETERMINATE` unless every candidate is known
unavailable or not ready.

## Readiness

`READY` is a fixture or register assertion that an alternative is included in
the model as eligible for use. It does **not** prove contractual, technical,
operational, capacity, data-synchronisation, or regulatory readiness in a real
deployment. `NOT_READY` cannot satisfy an alternative group. `UNKNOWN` does
not satisfy it conclusively and can produce an indeterminate result.

## Upstreams, regions, and cycles

Failure propagates only through declared availability relationships. A region
failure can affect a provider when the provider-to-region edge is explicitly
modelled as a required availability dependency. A location reported as metadata
alone must remain unverified and cannot be presented as proof of a regional
outage.

The MVP rejects a dependency cycle in the evaluated availability graph with a
clear diagnostic. It does not recurse indefinitely or choose an arbitrary
fixed point. A later model may support cycles only with documented semantics,
tests, and bounded convergence rules.

## Input and execution limits

The engine validates identifiers and bounds graph size, failure-set size,
paths, simulations, and candidate combinations. Uploaded text is treated as
data, never as executable instructions. The snapshot is immutable from the
simulator's perspective; counterfactuals use a separate copy-on-write snapshot.

## Worked synthetic examples

1. A UPI service with required `Vendor A` is unavailable when `Vendor A`
   fails.
2. A UPI service with a ready `ANY_OF` group containing independent `Vendor A`
   and `Vendor B` remains available when only `Vendor A` fails.
3. If both vendors require `Cloud C`, the failure of `Cloud C` makes both
   alternatives unavailable. The apparent vendor diversity does not preserve
   service availability.
4. If `Vendor B` has `UNKNOWN` readiness and `Vendor A` fails, the service is
   indeterminate rather than available.

These are semantic examples, not statements about production banking systems.
