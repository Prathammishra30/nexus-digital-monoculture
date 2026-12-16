"""Canonical immutable snapshots built from a :class:`graph.GraphStore`.

The persistence adapters remain mutable ingestion stores.  Counterfactual work
starts only after data is copied into these frozen contracts, so a simulation
cannot alter its source register or another investigation's graph.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from graph.base import GraphStore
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


class GraphSnapshotError(ValueError):
    """Safe validation error when a mutable store cannot form a snapshot."""


def _digest(payload: object) -> str:
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:24]


def _json_safe(value: Any) -> Any:
    """Copy untrusted adapter attributes into JSON-only immutable metadata."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item) for item in value]
    return str(value)


def _enum_or(default: Any, enum_type: type, value: Any) -> Any:
    if isinstance(value, enum_type):
        return value
    if isinstance(value, str):
        normalized = value.strip().upper()
        for member in enum_type:
            if member.value == normalized or member.name == normalized:
                return member
    return default


def _is_synthetic(record: Mapping[str, Any]) -> bool:
    return str(record.get("data_classification", "")).upper() == "SYNTHETIC"


def _provenance(record: Mapping[str, Any]) -> ProvenanceClassification:
    if record.get("provenance") is not None:
        return _enum_or(ProvenanceClassification.UNKNOWN, ProvenanceClassification, record.get("provenance"))
    if _is_synthetic(record):
        return ProvenanceClassification.SYNTHETIC
    return _enum_or(
        ProvenanceClassification.DECLARED if record.get("source") else ProvenanceClassification.UNKNOWN,
        ProvenanceClassification,
        record.get("provenance"),
    )


def _verification(record: Mapping[str, Any], *, reported_region: bool = False) -> VerificationStatus:
    if reported_region:
        # Phase 1 explicitly recorded this as metadata, not a verified outage path.
        return VerificationStatus.UNVERIFIED
    default = VerificationStatus.VERIFIED if _is_synthetic(record) and _provenance(record) is ProvenanceClassification.SYNTHETIC else VerificationStatus.UNVERIFIED
    return _enum_or(default, VerificationStatus, record.get("verification_status"))


def _node_kind(node_id: str, node_type: str) -> SystemicNodeKind:
    if node_id.startswith("sub_vendor:"):
        return SystemicNodeKind.SUB_VENDOR
    normalized = node_type.strip().lower().replace("-", "_")
    aliases = {
        "institution": SystemicNodeKind.INSTITUTION,
        "application": SystemicNodeKind.APPLICATION,
        "repository": SystemicNodeKind.APPLICATION,
        "service": SystemicNodeKind.SERVICE,
        "vendor": SystemicNodeKind.VENDOR,
        "sub_vendor": SystemicNodeKind.SUB_VENDOR,
        "cloud": SystemicNodeKind.CLOUD_PROVIDER,
        "cloud_provider": SystemicNodeKind.CLOUD_PROVIDER,
        "region": SystemicNodeKind.REGION,
        "hosting_region": SystemicNodeKind.REGION,
        "ai_provider": SystemicNodeKind.AI_PROVIDER,
        "ai_model": SystemicNodeKind.AI_MODEL,
        "agent": SystemicNodeKind.AGENT,
        "tool": SystemicNodeKind.TOOL,
        "data_source": SystemicNodeKind.DATA_SOURCE,
        "evidence": SystemicNodeKind.EVIDENCE,
    }
    return aliases.get(normalized, SystemicNodeKind.DATA_SOURCE)


def _edge_semantics(record: Mapping[str, Any]) -> DependencySemantics:
    explicit = record.get("dependency_semantics") or record.get("semantics")
    if explicit is not None:
        return _enum_or(DependencySemantics.UNKNOWN, DependencySemantics, explicit)
    relation = str(record.get("relationship_type", "")).upper()
    if relation in {"OFFERS_SERVICE", "PROVIDES"}:
        return DependencySemantics.NOT_A_DEPENDENCY
    if relation == "DEPENDS_ON":
        return DependencySemantics.REQUIRED
    if relation == "HOSTED_IN":
        return DependencySemantics.UNKNOWN if record.get("reported_by_register") else DependencySemantics.REQUIRED
    return DependencySemantics.UNKNOWN


def _readiness(record: Mapping[str, Any], semantics: DependencySemantics) -> ReadinessStatus:
    if record.get("readiness") is not None:
        return _enum_or(ReadinessStatus.UNKNOWN, ReadinessStatus, record.get("readiness"))
    return ReadinessStatus.READY if semantics is DependencySemantics.REQUIRED else ReadinessStatus.UNKNOWN


def _evidence_reference(
    evidence_id: str,
    record: Mapping[str, Any],
    provenance: ProvenanceClassification,
    verification: VerificationStatus,
    description: str,
) -> EvidenceReference:
    return EvidenceReference(
        evidence_id=evidence_id,
        source_path=str(record.get("source") or "unknown:local-graph"),
        source_type=provenance,
        verification_status=verification,
        description=description,
    )


def snapshot_from_store(
    store: GraphStore,
    *,
    owner_id: str = "local",
    max_nodes: int = 5_000,
    max_edges: int = 20_000,
) -> GraphSnapshot:
    """Copy a store into canonical contracts with generated resolvable evidence.

    Existing Phase 1 synthetic direct dependencies become verified *within the
    synthetic fixture*.  A Phase 1 ``HOSTED_IN`` edge marked
    ``reported_by_register`` remains an UNKNOWN semantic relationship with
    unverified evidence, avoiding a claim that it proves a real hosting path.
    """
    raw_nodes = store.list_nodes()
    raw_edges = store.list_edges()
    if len(raw_nodes) > max_nodes:
        raise GraphSnapshotError(f"graph has {len(raw_nodes)} nodes; limit is {max_nodes}")
    if len(raw_edges) > max_edges:
        raise GraphSnapshotError(f"graph has {len(raw_edges)} edges; limit is {max_edges}")

    evidence_by_id: dict[str, EvidenceReference] = {}
    nodes: list[SystemicNode] = []
    known_nodes: set[str] = set()
    for raw in raw_nodes:
        node_id = str(raw.get("id", ""))
        if not node_id:
            raise GraphSnapshotError("graph node is missing id")
        if node_id in known_nodes:
            raise GraphSnapshotError(f"graph contains duplicate node id '{node_id}'")
        known_nodes.add(node_id)
        provenance = _provenance(raw)
        verification = _verification(raw)
        evidence_id = str(raw.get("evidence_id") or f"evidence:{_digest(['node', node_id, raw.get('source')])}")
        evidence_by_id[evidence_id] = _evidence_reference(
            evidence_id,
            raw,
            provenance,
            verification,
            f"Node record for {node_id}",
        )
        metadata = {key: _json_safe(value) for key, value in raw.items() if key not in {"id", "name", "node_type"}}
        nodes.append(
            SystemicNode(
                node_id=node_id,
                label=str(raw.get("name") or node_id),
                entity_type=_node_kind(node_id, str(raw.get("node_type") or "data_source")),
                provenance=provenance,
                verification_status=verification,
                synthetic=_is_synthetic(raw),
                evidence_ids=(evidence_id,),
                metadata=freeze_metadata(metadata),
            )
        )

    edges: dict[str, SystemicEdge] = {}
    for raw in raw_edges:
        source_id = str(raw.get("source_id", ""))
        target_id = str(raw.get("target_id", ""))
        relationship_type = str(raw.get("relationship_type", ""))
        if not source_id or not target_id or not relationship_type:
            raise GraphSnapshotError("graph edge is missing source_id, target_id, or relationship_type")
        if source_id not in known_nodes or target_id not in known_nodes:
            raise GraphSnapshotError("graph edge references a missing node")
        semantics = _edge_semantics(raw)
        provenance = _provenance(raw)
        verification = _verification(raw, reported_region=bool(raw.get("reported_by_register")))
        readiness = _readiness(raw, semantics)
        alternative_group_id = raw.get("alternative_group_id")
        if alternative_group_id is not None:
            alternative_group_id = str(alternative_group_id)
        metadata = {
            key: _json_safe(value)
            for key, value in raw.items()
            if key not in {"source_id", "target_id", "relationship_type", "edge_id", "evidence_id"}
        }
        raw_edge_id = str(raw.get("edge_id") or "")
        edge_id = raw_edge_id if raw_edge_id.startswith("edge:") else stable_edge_id(
            source_id,
            target_id,
            relationship_type,
            semantics=semantics,
            alternative_group_id=alternative_group_id,
            metadata={
                "metadata": metadata,
                "provenance": provenance.value,
                "verification": verification.value,
                "readiness": readiness.value,
            },
        )
        evidence_id = str(raw.get("evidence_id") or f"evidence:{_digest(['edge', edge_id, raw.get('source')])}")
        evidence_by_id[evidence_id] = _evidence_reference(
            evidence_id,
            raw,
            provenance,
            verification,
            f"Relationship {relationship_type} from {source_id} to {target_id}",
        )
        edge = SystemicEdge(
            edge_id=edge_id,
            source_id=source_id,
            target_id=target_id,
            relationship_type=relationship_type,
            semantics=semantics,
            provenance=provenance,
            verification_status=verification,
            readiness=readiness,
            alternative_group_id=alternative_group_id,
            evidence_ids=(evidence_id,),
            metadata=freeze_metadata(metadata),
        )
        prior = edges.get(edge_id)
        if prior is not None and prior != edge:
            raise GraphSnapshotError(f"edge id '{edge_id}' is not semantically unique")
        edges[edge_id] = edge

    return GraphSnapshot.create(nodes=nodes, edges=edges.values(), evidence=evidence_by_id.values(), owner_id=owner_id)
