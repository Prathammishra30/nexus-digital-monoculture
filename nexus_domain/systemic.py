"""Immutable, evidence-aware contracts for NEXUS systemic analysis.

These models describe declared or observed graph facts. They never turn a
relationship into proof of availability, a complete data-flow map, or a
compliance conclusion.
"""

from __future__ import annotations

import hashlib
import json
import re
from enum import Enum
from itertools import chain
from typing import Any, Iterable, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


_IDENTIFIER_RE = re.compile(r"^[a-z][a-z0-9_-]*:[a-z0-9][a-z0-9:_-]*$")


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _stable_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _sorted_unique(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted(set(values)))


class FrozenContract(BaseModel):
    """Contract base that rejects extras and freezes top-level values."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class SystemicNodeKind(str, Enum):
    INSTITUTION = "institution"
    APPLICATION = "application"
    SERVICE = "service"
    VENDOR = "vendor"
    SUB_VENDOR = "sub_vendor"
    CLOUD_PROVIDER = "cloud_provider"
    REGION = "region"
    AI_PROVIDER = "ai_provider"
    AI_MODEL = "ai_model"
    AGENT = "agent"
    TOOL = "tool"
    DATA_SOURCE = "data_source"
    EVIDENCE = "evidence"


class ProvenanceClassification(str, Enum):
    DECLARED = "DECLARED"
    OBSERVED = "OBSERVED"
    INFERRED = "INFERRED"
    SYNTHETIC = "SYNTHETIC"
    UNKNOWN = "UNKNOWN"


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    UNKNOWN = "UNKNOWN"
    REJECTED = "REJECTED"


class DependencySemantics(str, Enum):
    REQUIRED = "REQUIRED"
    ALTERNATIVE = "ALTERNATIVE"
    UNKNOWN = "UNKNOWN"
    NOT_A_DEPENDENCY = "NOT_A_DEPENDENCY"


class ReadinessStatus(str, Enum):
    READY = "READY"
    NOT_READY = "NOT_READY"
    UNKNOWN = "UNKNOWN"


class AvailabilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    INDETERMINATE = "INDETERMINATE"


class ConcentrationStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class MetadataEntry(FrozenContract):
    """Canonical immutable JSON metadata; decoded values are detached copies."""

    key: str = Field(min_length=1)
    value_json: str = Field(min_length=1)

    @field_validator("value_json")
    @classmethod
    def require_json(cls, value: str) -> str:
        try:
            return _canonical_json(json.loads(value, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite number"))))
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError("value_json must contain JSON") from exc

    @property
    def value(self) -> Any:
        return json.loads(self.value_json)


def freeze_metadata(values: Mapping[str, Any] | None = None) -> tuple[MetadataEntry, ...]:
    return tuple(
        MetadataEntry(key=str(key), value_json=_canonical_json(value))
        for key, value in sorted((values or {}).items(), key=lambda item: str(item[0]))
    )


def thaw_metadata(values: Sequence[MetadataEntry]) -> dict[str, Any]:
    return {item.key: item.value for item in values}


class EvidenceReference(FrozenContract):
    evidence_id: str = Field(min_length=1)
    source_path: str = Field(min_length=1)
    source_type: ProvenanceClassification
    verification_status: VerificationStatus
    description: str = Field(min_length=1)

    @model_validator(mode="after")
    def inferred_is_not_verified(self) -> "EvidenceReference":
        if self.source_type is ProvenanceClassification.INFERRED and self.verification_status is VerificationStatus.VERIFIED:
            raise ValueError("inferred evidence cannot be marked verified")
        return self

    @field_validator("evidence_id")
    @classmethod
    def validate_identifier(cls, value: str) -> str:
        if not _IDENTIFIER_RE.fullmatch(value):
            raise ValueError("evidence_id must be a stable typed identifier")
        return value


class SystemicNode(FrozenContract):
    node_id: str = Field(min_length=3)
    label: str = Field(min_length=1)
    entity_type: SystemicNodeKind
    provenance: ProvenanceClassification
    verification_status: VerificationStatus
    synthetic: bool = False
    evidence_ids: tuple[str, ...] = Field(min_length=1)
    metadata: tuple[MetadataEntry, ...] = Field(default_factory=tuple)

    @model_validator(mode="after")
    def inferred_is_not_verified(self) -> "SystemicNode":
        if self.provenance is ProvenanceClassification.INFERRED and self.verification_status is VerificationStatus.VERIFIED:
            raise ValueError("an inferred node cannot be marked VERIFIED")
        return self

    @field_validator("metadata")
    @classmethod
    def normalize_metadata(cls, value: Sequence[MetadataEntry]) -> tuple[MetadataEntry, ...]:
        if len({item.key for item in value}) != len(value):
            raise ValueError("duplicate metadata keys")
        return tuple(sorted(value, key=lambda item: item.key))

    @field_validator("node_id")
    @classmethod
    def validate_identifier(cls, value: str) -> str:
        if not _IDENTIFIER_RE.fullmatch(value):
            raise ValueError("node_id must be a stable typed identifier")
        return value

    @field_validator("evidence_ids")
    @classmethod
    def normalize_evidence_ids(cls, value: Sequence[str]) -> tuple[str, ...]:
        return _sorted_unique(value)

    @property
    def metadata_dict(self) -> dict[str, Any]:
        return thaw_metadata(self.metadata)


class SystemicEdge(FrozenContract):
    """Directed consumer -> provider relationship with availability semantics."""

    edge_id: str = Field(min_length=3)
    source_id: str = Field(min_length=3)
    target_id: str = Field(min_length=3)
    relationship_type: str = Field(min_length=1)
    semantics: DependencySemantics
    provenance: ProvenanceClassification
    verification_status: VerificationStatus
    readiness: ReadinessStatus = ReadinessStatus.UNKNOWN
    alternative_group_id: str | None = None
    evidence_ids: tuple[str, ...] = Field(min_length=1)
    metadata: tuple[MetadataEntry, ...] = Field(default_factory=tuple)

    @field_validator("metadata")
    @classmethod
    def normalize_metadata(cls, value: Sequence[MetadataEntry]) -> tuple[MetadataEntry, ...]:
        if len({item.key for item in value}) != len(value):
            raise ValueError("duplicate metadata keys")
        return tuple(sorted(value, key=lambda item: item.key))

    @field_validator("edge_id", "source_id", "target_id")
    @classmethod
    def validate_identifier(cls, value: str) -> str:
        if not _IDENTIFIER_RE.fullmatch(value):
            raise ValueError("edge and node identifiers must be stable typed identifiers")
        return value

    @field_validator("evidence_ids")
    @classmethod
    def normalize_evidence_ids(cls, value: Sequence[str]) -> tuple[str, ...]:
        return _sorted_unique(value)

    @model_validator(mode="after")
    def validate_semantics(self) -> "SystemicEdge":
        if self.semantics is DependencySemantics.ALTERNATIVE and not self.alternative_group_id:
            raise ValueError("ALTERNATIVE edges require an alternative_group_id")
        if self.semantics is not DependencySemantics.ALTERNATIVE and self.alternative_group_id:
            raise ValueError("only ALTERNATIVE edges may carry alternative_group_id")
        if self.provenance is ProvenanceClassification.INFERRED and self.verification_status is VerificationStatus.VERIFIED:
            raise ValueError("an inferred relationship cannot be marked VERIFIED")
        return self

    @property
    def metadata_dict(self) -> dict[str, Any]:
        return thaw_metadata(self.metadata)


def stable_edge_id(
    source_id: str,
    target_id: str,
    relationship_type: str,
    *,
    semantics: DependencySemantics,
    alternative_group_id: str | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> str:
    """Stable multi-edge identity independent of input record ordering."""
    digest = _stable_hash(
        {
            "source_id": source_id,
            "target_id": target_id,
            "relationship_type": relationship_type,
            "semantics": semantics.value,
            "alternative_group_id": alternative_group_id,
            "metadata": json.loads(_canonical_json(metadata or {})),
        }
    )
    return f"edge:{digest[:24]}"


class GraphSnapshotReference(FrozenContract):
    snapshot_hash: str = Field(min_length=64, max_length=64)
    owner_id: str = "local"
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)

    @field_validator("evidence_ids")
    @classmethod
    def normalize_evidence_ids(cls, value: Sequence[str]) -> tuple[str, ...]:
        return _sorted_unique(value)


class GraphSnapshot(FrozenContract):
    """Canonical immutable graph content, with a deterministic SHA-256 hash."""

    schema_version: str = "2.0"
    owner_id: str = "local"
    nodes: tuple[SystemicNode, ...] = Field(min_length=1)
    edges: tuple[SystemicEdge, ...] = Field(default_factory=tuple)
    evidence: tuple[EvidenceReference, ...] = Field(default_factory=tuple)
    snapshot_hash: str = Field(default="", min_length=0, max_length=64)

    @classmethod
    def create(
        cls,
        *,
        nodes: Iterable[SystemicNode],
        edges: Iterable[SystemicEdge] = (),
        evidence: Iterable[EvidenceReference] = (),
        owner_id: str = "local",
        schema_version: str = "2.0",
    ) -> "GraphSnapshot":
        sorted_nodes = tuple(sorted(nodes, key=lambda item: item.node_id))
        sorted_edges = tuple(sorted(edges, key=lambda item: item.edge_id))
        sorted_evidence = tuple(sorted(evidence, key=lambda item: item.evidence_id))
        payload = cls._payload(schema_version, owner_id, sorted_nodes, sorted_edges, sorted_evidence)
        return cls(
            schema_version=schema_version,
            owner_id=owner_id,
            nodes=sorted_nodes,
            edges=sorted_edges,
            evidence=sorted_evidence,
            snapshot_hash=_stable_hash(payload),
        )

    @staticmethod
    def _payload(
        schema_version: str,
        owner_id: str,
        nodes: Sequence[SystemicNode],
        edges: Sequence[SystemicEdge],
        evidence: Sequence[EvidenceReference],
    ) -> dict[str, Any]:
        return {
            "schema_version": schema_version,
            "owner_id": owner_id,
            "nodes": [item.model_dump(mode="json") for item in nodes],
            "edges": [item.model_dump(mode="json") for item in edges],
            "evidence": [item.model_dump(mode="json") for item in evidence],
        }

    @model_validator(mode="after")
    def validate_and_hash(self) -> "GraphSnapshot":
        node_ids = tuple(item.node_id for item in self.nodes)
        edge_ids = tuple(item.edge_id for item in self.edges)
        evidence_ids = tuple(item.evidence_id for item in self.evidence)
        if len(node_ids) != len(set(node_ids)) or len(edge_ids) != len(set(edge_ids)):
            raise ValueError("snapshot contains duplicate node or edge IDs")
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("snapshot contains duplicate evidence IDs")
        node_set = set(node_ids)
        if any(item.source_id not in node_set or item.target_id not in node_set for item in self.edges):
            raise ValueError("snapshot edge references a missing node")
        evidence_set = set(evidence_ids)
        referenced = set(chain.from_iterable(item.evidence_ids for item in self.nodes))
        referenced.update(chain.from_iterable(item.evidence_ids for item in self.edges))
        unresolved = sorted(referenced - evidence_set)
        if unresolved:
            raise ValueError(f"snapshot has unresolved evidence IDs: {', '.join(unresolved)}")
        refs = {item.evidence_id: item for item in self.evidence}
        for item in (*self.nodes, *self.edges):
            if item.verification_status is VerificationStatus.VERIFIED and any(
                refs[evidence_id].verification_status is not VerificationStatus.VERIFIED
                or refs[evidence_id].source_type is ProvenanceClassification.INFERRED
                for evidence_id in item.evidence_ids
            ):
                raise ValueError("verified graph records require verified, non-inferred evidence")
        nodes = tuple(sorted(self.nodes, key=lambda item: item.node_id))
        edges = tuple(sorted(self.edges, key=lambda item: item.edge_id))
        evidence = tuple(sorted(self.evidence, key=lambda item: item.evidence_id))
        expected = _stable_hash(self._payload(self.schema_version, self.owner_id, nodes, edges, evidence))
        if self.snapshot_hash and self.snapshot_hash != expected:
            raise ValueError("snapshot_hash does not match canonical snapshot content")
        object.__setattr__(self, "nodes", nodes)
        object.__setattr__(self, "edges", edges)
        object.__setattr__(self, "evidence", evidence)
        object.__setattr__(self, "snapshot_hash", expected)
        return self

    @property
    def reference(self) -> GraphSnapshotReference:
        return GraphSnapshotReference(
            snapshot_hash=self.snapshot_hash,
            owner_id=self.owner_id,
            evidence_ids=tuple(item.evidence_id for item in self.evidence),
        )

    @property
    def node_by_id(self) -> dict[str, SystemicNode]:
        return {item.node_id: item for item in self.nodes}

    @property
    def edge_by_id(self) -> dict[str, SystemicEdge]:
        return {item.edge_id: item for item in self.edges}

    def with_changes(
        self,
        *,
        edges: Iterable[SystemicEdge] | None = None,
        evidence: Iterable[EvidenceReference] | None = None,
    ) -> "GraphSnapshot":
        return GraphSnapshot.create(
            nodes=self.nodes,
            edges=self.edges if edges is None else edges,
            evidence=self.evidence if evidence is None else evidence,
            owner_id=self.owner_id,
            schema_version=self.schema_version,
        )


class Assumption(FrozenContract):
    assumption_id: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    source: str = Field(min_length=1)


class ComputationLimit(FrozenContract):
    """Defensive bounds for local deterministic analysis."""

    max_failed_dependencies: int = Field(default=8, ge=1, le=32)
    max_graph_nodes: int = Field(default=5_000, ge=1, le=100_000)
    max_graph_edges: int = Field(default=20_000, ge=0, le=500_000)
    max_paths_per_service: int = Field(default=20, ge=1, le=200)
    max_path_depth: int = Field(default=20, ge=1, le=100)
    max_candidate_count: int = Field(default=100, ge=1, le=2_000)
    max_simulation_count: int = Field(default=500, ge=1, le=10_000)
    max_runtime_ms: int = Field(default=5_000, ge=1, le=120_000)
    max_failure_set_size: int = Field(default=2, ge=1, le=4)


class SimulationRequest(FrozenContract):
    failed_dependency_ids: tuple[str, ...] = Field(min_length=1)
    criticality_threshold: int = Field(default=4, ge=1, le=5)
    duration_hours: float | None = Field(default=None, gt=0, le=8_760)
    limits: ComputationLimit = Field(default_factory=ComputationLimit)
    measure_execution_time: bool = False
    assumptions: tuple[Assumption, ...] = Field(default_factory=tuple)

    @field_validator("failed_dependency_ids")
    @classmethod
    def normalize_failure_ids(cls, value: Sequence[str]) -> tuple[str, ...]:
        normalized = _sorted_unique(value)
        if not normalized:
            raise ValueError("at least one failed dependency is required")
        if any(not _IDENTIFIER_RE.fullmatch(item) for item in normalized):
            raise ValueError("failed dependency IDs must be stable typed identifiers")
        return normalized


class AvailabilityRecord(FrozenContract):
    node_id: str
    status: AvailabilityStatus
    reason: str = Field(min_length=1)
    dependency_edge_ids: tuple[str, ...] = Field(default_factory=tuple)


class DependencyPathEvidence(FrozenContract):
    subject_node_id: str
    failed_dependency_id: str
    node_ids: tuple[str, ...] = Field(min_length=2)
    edge_ids: tuple[str, ...] = Field(default_factory=tuple)
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)
    explanation: str = Field(min_length=1)


class SimulationResult(FrozenContract):
    """Semantic result identity excludes measured execution-time telemetry."""

    snapshot: GraphSnapshotReference
    failed_dependency_ids: tuple[str, ...]
    criticality_threshold: int = Field(default=4, ge=1, le=5)
    duration_hours: float | None = Field(default=None, gt=0, le=8_760)
    affected_institution_ids: tuple[str, ...] = Field(default_factory=tuple)
    unavailable_service_instance_ids: tuple[str, ...] = Field(default_factory=tuple)
    indeterminate_service_instance_ids: tuple[str, ...] = Field(default_factory=tuple)
    affected_vendor_ids: tuple[str, ...] = Field(default_factory=tuple)
    critical_service_instance_ids: tuple[str, ...] = Field(default_factory=tuple)
    criticality_weighted_impact: int = Field(default=0, ge=0)
    dependency_paths: tuple[DependencyPathEvidence, ...] = Field(default_factory=tuple)
    availability: tuple[AvailabilityRecord, ...] = Field(default_factory=tuple)
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)
    assumptions: tuple[Assumption, ...] = Field(default_factory=tuple)
    limitations: tuple[str, ...] = Field(default_factory=tuple)
    semantic_hash: str = ""
    simulation_id: str = ""
    execution_time_ms: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def stabilize_identity(self) -> "SimulationResult":
        payload = self.model_dump(mode="json", exclude={"semantic_hash", "simulation_id", "execution_time_ms"})
        semantic_hash = _stable_hash(payload)
        if self.semantic_hash and self.semantic_hash != semantic_hash:
            raise ValueError("semantic_hash does not match deterministic result content")
        simulation_id = f"simulation:{semantic_hash[:24]}"
        if self.simulation_id and self.simulation_id != simulation_id:
            raise ValueError("simulation_id does not match deterministic result content")
        object.__setattr__(self, "semantic_hash", semantic_hash)
        object.__setattr__(self, "simulation_id", simulation_id)
        return self


class VendorAllocation(FrozenContract):
    vendor_id: str
    service_instance_count: int = Field(ge=0)
    share_percent: float = Field(ge=0, le=100)


class ConcentrationResult(FrozenContract):
    service_category: str
    status: ConcentrationStatus
    allocation_unit: str
    denominator: int = Field(ge=0)
    allocations: tuple[VendorAllocation, ...] = Field(default_factory=tuple)
    hhi: float | None = Field(default=None, ge=0, le=10_000)
    limitations: tuple[str, ...] = Field(default_factory=tuple)
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)


class SpofFinding(FrozenContract):
    dependency_id: str
    threshold_institutions: int = Field(ge=1)
    affected_institution_ids: tuple[str, ...]
    unavailable_service_instance_ids: tuple[str, ...]
    criticality_weighted_impact: int = Field(ge=0)
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)
    limitations: tuple[str, ...] = Field(default_factory=tuple)


class CommonModeFinding(FrozenContract):
    service_instance_id: str
    primary_provider_id: str
    backup_provider_id: str
    shared_upstream_dependency_id: str
    primary_path: DependencyPathEvidence
    backup_path: DependencyPathEvidence
    readiness_assumptions: tuple[str, ...]
    consequence: SimulationResult
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)
    limitations: tuple[str, ...] = Field(default_factory=tuple)


class MinimalFailureSet(FrozenContract):
    target_service_instance_id: str
    failed_dependency_ids: tuple[str, ...] = Field(min_length=1)
    cardinality: int = Field(ge=1)
    supporting_paths: tuple[DependencyPathEvidence, ...] = Field(default_factory=tuple)
    consequence: SimulationResult
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)
    search_completed: bool
    search_limits: ComputationLimit
    limitations: tuple[str, ...] = Field(default_factory=tuple)

    @model_validator(mode="after")
    def verify_cardinality(self) -> "MinimalFailureSet":
        if self.cardinality != len(self.failed_dependency_ids):
            raise ValueError("cardinality must match the number of failed dependencies")
        return self


class MinimalFailureSetSearch(FrozenContract):
    findings: tuple[MinimalFailureSet, ...]
    search_completed: bool
    limitations: tuple[str, ...] = ()
    search_limits: ComputationLimit


class MitigationKind(str, Enum):
    ADD_ELIGIBLE_BACKUP = "ADD_ELIGIBLE_BACKUP"
    REPLACE_PRIMARY = "REPLACE_PRIMARY"
    ADD_INDEPENDENT_UPSTREAM = "ADD_INDEPENDENT_UPSTREAM"
    MODIFY_ALTERNATIVE_GROUP = "MODIFY_ALTERNATIVE_GROUP"
    CHANGE_BACKUP_READINESS = "CHANGE_BACKUP_READINESS"


class MitigationIntervention(FrozenContract):
    kind: MitigationKind
    service_instance_id: str | None = None
    provider_id: str | None = None
    edge_id: str | None = None
    readiness: ReadinessStatus | None = None
    dependency_edge: SystemicEdge | None = None
    alternative_group_id: str | None = None
    note: str = Field(min_length=1)


class MitigationRequest(FrozenContract):
    interventions: tuple[MitigationIntervention, ...] = Field(min_length=1, max_length=100)
    scenario_requests: tuple[SimulationRequest, ...] = Field(min_length=1, max_length=32)
    assumptions: tuple[Assumption, ...] = Field(default_factory=tuple)


class ScenarioComparison(FrozenContract):
    baseline: SimulationResult
    modified: SimulationResult
    impact_reduction: int
    percentage_reduction: float | None = Field(default=None, le=100)
    remaining_exposure: int = Field(ge=0)
    explanation: str = ""
    restored_service_ids: tuple[str, ...] = ()
    newly_unavailable_service_ids: tuple[str, ...] = ()


class MitigationResult(FrozenContract):
    baseline_snapshot: GraphSnapshotReference
    modified_snapshot: GraphSnapshotReference
    comparisons: tuple[ScenarioComparison, ...]
    shared_upstream_warnings: tuple[str, ...] = Field(default_factory=tuple)
    evidence_ids: tuple[str, ...] = Field(default_factory=tuple)
    assumptions: tuple[Assumption, ...] = Field(default_factory=tuple)
    limitations: tuple[str, ...] = Field(default_factory=tuple)
