"""Small, independently understandable immutable graph fixtures for Phase 2."""

from __future__ import annotations

from collections.abc import Iterable

from nexus_domain import (
    DependencySemantics,
    EvidenceReference,
    GraphSnapshot,
    ProvenanceClassification,
    ReadinessStatus,
    SystemicEdge,
    SystemicNode,
    SystemicNodeKind,
    VerificationStatus,
    freeze_metadata,
    stable_edge_id,
)


def node(node_id: str, kind: SystemicNodeKind, *, criticality: int | None = None) -> SystemicNode:
    evidence_id = f"evidence:node-{node_id.replace(':', '-') }"
    metadata = {"criticality": criticality} if criticality is not None else {}
    return SystemicNode(
        node_id=node_id,
        label=node_id,
        entity_type=kind,
        provenance=ProvenanceClassification.SYNTHETIC,
        verification_status=VerificationStatus.VERIFIED,
        synthetic=True,
        evidence_ids=(evidence_id,),
        metadata=freeze_metadata(metadata),
    )


def edge(
    source_id: str,
    target_id: str,
    *,
    semantics: DependencySemantics = DependencySemantics.REQUIRED,
    group: str | None = None,
    readiness: ReadinessStatus = ReadinessStatus.READY,
    verification: VerificationStatus = VerificationStatus.VERIFIED,
    relationship_type: str = "DEPENDS_ON",
    metadata: dict | None = None,
) -> SystemicEdge:
    data = dict(metadata or {})
    if target_id == "vendor:primary" and source_id.startswith("service:"):
        data.setdefault("provider_role", "primary")
    if target_id == "vendor:backup" and source_id.startswith("service:"):
        data.setdefault("provider_role", "backup")
    edge_id = stable_edge_id(
        source_id,
        target_id,
        relationship_type,
        semantics=semantics,
        alternative_group_id=group,
        metadata={**data, "readiness": readiness.value, "verification": verification.value},
    )
    evidence_id = f"evidence:edge-{edge_id.split(':', 1)[1]}"
    return SystemicEdge(
        edge_id=edge_id,
        source_id=source_id,
        target_id=target_id,
        relationship_type=relationship_type,
        semantics=semantics,
        provenance=ProvenanceClassification.SYNTHETIC,
        verification_status=verification,
        readiness=readiness,
        alternative_group_id=group,
        evidence_ids=(evidence_id,),
        metadata=freeze_metadata(data),
    )


def owns(institution_id: str, service_id: str) -> SystemicEdge:
    return edge(
        institution_id,
        service_id,
        semantics=DependencySemantics.NOT_A_DEPENDENCY,
        relationship_type="OFFERS_SERVICE",
    )


def snapshot(nodes: Iterable[SystemicNode], edges: Iterable[SystemicEdge]) -> GraphSnapshot:
    node_list = tuple(nodes)
    edge_list = tuple(edges)
    refs: list[EvidenceReference] = []
    for item in node_list:
        for evidence_id in item.evidence_ids:
            refs.append(
                EvidenceReference(
                    evidence_id=evidence_id,
                    source_path="synthetic:phase-2-fixture",
                    source_type=ProvenanceClassification.SYNTHETIC,
                    verification_status=item.verification_status,
                    description=f"Synthetic node fixture {item.node_id}",
                )
            )
    for item in edge_list:
        for evidence_id in item.evidence_ids:
            refs.append(
                EvidenceReference(
                    evidence_id=evidence_id,
                    source_path="synthetic:phase-2-fixture",
                    source_type=ProvenanceClassification.SYNTHETIC,
                    verification_status=item.verification_status,
                    description=f"Synthetic edge fixture {item.edge_id}",
                )
            )
    return GraphSnapshot.create(nodes=node_list, edges=edge_list, evidence=refs, owner_id="synthetic-fixtures")


def mandatory_vendor_snapshot() -> GraphSnapshot:
    nodes = (
        node("institution:alpha", SystemicNodeKind.INSTITUTION),
        node("service:alpha-cbs", SystemicNodeKind.SERVICE, criticality=5),
        node("vendor:primary", SystemicNodeKind.VENDOR),
    )
    return snapshot(nodes, (owns("institution:alpha", "service:alpha-cbs"), edge("service:alpha-cbs", "vendor:primary")))


def independent_backup_snapshot() -> GraphSnapshot:
    nodes = (
        node("institution:alpha", SystemicNodeKind.INSTITUTION),
        node("service:alpha-upi", SystemicNodeKind.SERVICE, criticality=5),
        node("vendor:primary", SystemicNodeKind.VENDOR),
        node("vendor:backup", SystemicNodeKind.VENDOR),
    )
    return snapshot(
        nodes,
        (
            owns("institution:alpha", "service:alpha-upi"),
            edge("service:alpha-upi", "vendor:primary", semantics=DependencySemantics.ALTERNATIVE, group="alt:alpha-upi"),
            edge("service:alpha-upi", "vendor:backup", semantics=DependencySemantics.ALTERNATIVE, group="alt:alpha-upi"),
        ),
    )


def correlated_backup_snapshot() -> GraphSnapshot:
    nodes = (
        node("institution:alpha", SystemicNodeKind.INSTITUTION),
        node("service:alpha-upi", SystemicNodeKind.SERVICE, criticality=5),
        node("vendor:primary", SystemicNodeKind.VENDOR),
        node("vendor:backup", SystemicNodeKind.VENDOR),
        node("cloud:shared", SystemicNodeKind.CLOUD_PROVIDER),
    )
    return snapshot(
        nodes,
        (
            owns("institution:alpha", "service:alpha-upi"),
            edge("service:alpha-upi", "vendor:primary", semantics=DependencySemantics.ALTERNATIVE, group="alt:alpha-upi"),
            edge("service:alpha-upi", "vendor:backup", semantics=DependencySemantics.ALTERNATIVE, group="alt:alpha-upi"),
            edge("vendor:primary", "cloud:shared"),
            edge("vendor:backup", "cloud:shared"),
        ),
    )


def alternative_upstream_snapshot() -> GraphSnapshot:
    nodes = (
        node("institution:alpha", SystemicNodeKind.INSTITUTION),
        node("service:alpha-upi", SystemicNodeKind.SERVICE, criticality=5),
        node("vendor:primary", SystemicNodeKind.VENDOR),
        node("vendor:backup", SystemicNodeKind.VENDOR),
        node("cloud:shared", SystemicNodeKind.CLOUD_PROVIDER),
        node("cloud:independent", SystemicNodeKind.CLOUD_PROVIDER),
    )
    return snapshot(
        nodes,
        (
            owns("institution:alpha", "service:alpha-upi"),
            edge("service:alpha-upi", "vendor:primary", semantics=DependencySemantics.ALTERNATIVE, group="alt:alpha-upi"),
            edge("service:alpha-upi", "vendor:backup", semantics=DependencySemantics.ALTERNATIVE, group="alt:alpha-upi"),
            edge("vendor:primary", "cloud:shared"),
            edge("vendor:backup", "cloud:shared", semantics=DependencySemantics.ALTERNATIVE, group="alt:backup-cloud"),
            edge("vendor:backup", "cloud:independent", semantics=DependencySemantics.ALTERNATIVE, group="alt:backup-cloud"),
        ),
    )


def unknown_readiness_snapshot() -> GraphSnapshot:
    base = independent_backup_snapshot()
    edges = []
    for item in base.edges:
        if item.target_id == "vendor:backup":
            edges.append(
                SystemicEdge(
                    **{**item.model_dump(), "readiness": ReadinessStatus.UNKNOWN}
                )
            )
        else:
            edges.append(item)
    return base.with_changes(edges=edges)


def region_failure_snapshot() -> GraphSnapshot:
    nodes = (
        node("institution:alpha", SystemicNodeKind.INSTITUTION),
        node("service:alpha-atm", SystemicNodeKind.SERVICE, criticality=4),
        node("vendor:atm", SystemicNodeKind.VENDOR),
        node("region:west", SystemicNodeKind.REGION),
    )
    return snapshot(
        nodes,
        (
            owns("institution:alpha", "service:alpha-atm"),
            edge("service:alpha-atm", "vendor:atm"),
            edge("vendor:atm", "region:west", relationship_type="HOSTED_IN"),
        ),
    )


def cyclic_snapshot() -> GraphSnapshot:
    nodes = (
        node("institution:alpha", SystemicNodeKind.INSTITUTION),
        node("service:alpha-cbs", SystemicNodeKind.SERVICE, criticality=5),
        node("vendor:a", SystemicNodeKind.VENDOR),
        node("vendor:b", SystemicNodeKind.VENDOR),
    )
    return snapshot(
        nodes,
        (
            owns("institution:alpha", "service:alpha-cbs"),
            edge("service:alpha-cbs", "vendor:a"),
            edge("vendor:a", "vendor:b"),
            edge("vendor:b", "vendor:a"),
        ),
    )


def ai_provider_snapshot() -> GraphSnapshot:
    """Domain-independence fixture only; not actual Mirror telemetry."""
    nodes = (
        node("agent:cortex", SystemicNodeKind.AGENT),
        node("tool:risk-engine", SystemicNodeKind.TOOL),
        node("tool:report-generation", SystemicNodeKind.TOOL),
        node("ai_provider:external-llm", SystemicNodeKind.AI_PROVIDER),
        node("tool:offline-deterministic", SystemicNodeKind.TOOL),
    )
    return snapshot(
        nodes,
        (
            edge("agent:cortex", "tool:risk-engine"),
            edge("agent:cortex", "ai_provider:external-llm", semantics=DependencySemantics.ALTERNATIVE, group="alt:planner"),
            edge("agent:cortex", "tool:offline-deterministic", semantics=DependencySemantics.ALTERNATIVE, group="alt:planner"),
            edge("tool:report-generation", "tool:risk-engine"),
        ),
    )
