"""Isolated hypothetical edits and paired replay of failure scenarios."""

from __future__ import annotations

import re
from time import perf_counter

from nexus_domain import (
    ComputationLimit,
    DependencySemantics as Semantics,
    EvidenceReference,
    GraphSnapshot,
    MitigationIntervention,
    MitigationKind as Kind,
    MitigationRequest,
    MitigationResult,
    ProvenanceClassification as Source,
    ReadinessStatus as Readiness,
    ScenarioComparison,
    SimulationResult,
    SystemicEdge,
    SystemicNodeKind as Node,
    VerificationStatus as Verification,
    freeze_metadata,
    stable_edge_id,
)

from .errors import ComputationLimitExceeded, CounterfactualError


_PROVIDERS = frozenset({Node.VENDOR, Node.SUB_VENDOR, Node.CLOUD_PROVIDER, Node.AI_PROVIDER, Node.TOOL})
_UPSTREAM = _PROVIDERS | {Node.REGION, Node.AI_MODEL, Node.DATA_SOURCE}
_GROUP_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9:_-]{0,255}")


def _validate_fields(change: MitigationIntervention, *allowed: str) -> None:
    fields = change.model_dump(exclude_none=True).keys() - {"kind", "note", *allowed}
    if fields:
        raise CounterfactualError(f"Unexpected fields for {change.kind.value}: {sorted(fields)}")


class _Editor:
    """Local working set. Only publish a new snapshot after all edits validate."""

    def __init__(self, snapshot: GraphSnapshot):
        self.nodes = snapshot.node_by_id
        self.edges = snapshot.edge_by_id
        self.evidence = {ref.evidence_id: ref for ref in snapshot.evidence}

    def _record(
        self,
        source: str,
        target: str,
        relation: str,
        group: str | None,
        readiness: Readiness,
        role: str,
        previous: SystemicEdge | None = None,
    ) -> None:
        """Rebuild the typed edge and record the hypothetical assumption separately."""
        if group is not None and not _GROUP_ID.fullmatch(group):
            raise CounterfactualError("Invalid alternative group identifier")
        if previous and (
            previous.verification_status is not Verification.VERIFIED
            or previous.provenance in {Source.INFERRED, Source.UNKNOWN}
        ):
            raise CounterfactualError("Cannot convert unverified dependency evidence into a mitigation")
        endpoints = self.nodes[source], self.nodes[target]
        if any(n.provenance in {Source.INFERRED, Source.UNKNOWN} for n in endpoints):
            raise CounterfactualError("Cannot rely on inferred or unknown endpoint evidence")
        synthetic = all(
            n.synthetic and n.provenance is Source.SYNTHETIC
            and n.verification_status is Verification.VERIFIED for n in endpoints
        )
        provenance = Source.SYNTHETIC if synthetic else Source.DECLARED
        verification = Verification.VERIFIED if synthetic else Verification.UNVERIFIED
        semantics = Semantics.ALTERNATIVE if group else Semantics.REQUIRED
        metadata = {}
        if previous and previous.target_id == target:
            # Retain factual metadata but never copy superseded status or evidence labels.
            metadata = {
                key: value for key, value in previous.metadata_dict.items()
                if key not in {
                    "source", "evidence_id", "dependency_semantics", "semantics", "readiness",
                    "alternative_group_id", "provenance", "verification_status", "relationship_role",
                }
            }
        metadata.update(hypothetical=True, provider_role=role)
        if previous:
            metadata["replaces"] = previous.edge_id
        edge_id = stable_edge_id(
            source, target, relation, semantics=semantics, alternative_group_id=group,
            metadata={**metadata, "readiness": readiness.value},
        )
        evidence_id = edge_id.replace("edge:", "evidence:mitigation-")
        if edge_id in self.edges or evidence_id in self.evidence:
            raise CounterfactualError("Conflicting hypothetical edge or evidence identifier")
        self.evidence[evidence_id] = EvidenceReference(
            evidence_id=evidence_id,
            source_path="hypothetical:counterfactual-mitigation",
            source_type=provenance,
            verification_status=verification,
            description=f"Hypothetical {role} {source} -> {target}, readiness {readiness.value}",
        )
        if previous:
            del self.edges[previous.edge_id]
        self.edges[edge_id] = SystemicEdge(
            edge_id=edge_id, source_id=source, target_id=target, relationship_type=relation,
            semantics=semantics, alternative_group_id=group, readiness=readiness,
            verification_status=verification, provenance=provenance, metadata=freeze_metadata(metadata),
            evidence_ids=(evidence_id,),
        )

    def _change_group_or_readiness(self, change: MitigationIntervention) -> None:
        edge = self.edges.get(change.edge_id)
        if edge is None or edge.semantics is not Semantics.ALTERNATIVE:
            raise CounterfactualError("Expected an existing alternative edge")
        group = edge.alternative_group_id
        readiness = edge.readiness
        role = edge.metadata_dict.get("provider_role")
        if role not in ("primary", "backup"):
            raise CounterfactualError("The alternative must have an explicit primary or backup role")
        if change.kind is Kind.CHANGE_BACKUP_READINESS:
            _validate_fields(change, "edge_id", "readiness")
            if role != "backup" or change.readiness is None or readiness is change.readiness:
                raise CounterfactualError("Select a backup and supply a different readiness")
            readiness = change.readiness
        else:
            _validate_fields(change, "edge_id", "alternative_group_id")
            if not change.alternative_group_id or change.alternative_group_id == group:
                raise CounterfactualError("A different alternative group is required")
            group = change.alternative_group_id
            if role == "primary" and any(
                item.source_id == edge.source_id and item.alternative_group_id == group
                and item.metadata_dict.get("provider_role") == "primary"
                for item in self.edges.values()
            ):
                raise CounterfactualError("Cannot assign multiple primaries to one group")
        self._record(edge.source_id, edge.target_id, edge.relationship_type, group, readiness, role, edge)

    def _add_or_replace(
        self, change: MitigationIntervention, source: str, target: str,
        relation: str, group: str | None, readiness: Readiness | None,
    ) -> None:
        candidates = [
            edge for edge in self.edges.values()
            if edge.source_id == source and edge.relationship_type == relation
            and edge.semantics in {Semantics.REQUIRED, Semantics.ALTERNATIVE}
        ]
        if source == target or any(edge.target_id == target for edge in candidates):
            raise CounterfactualError("A distinct provider is required")
        primaries = [
            edge for edge in candidates
            if (edge.semantics is Semantics.REQUIRED or edge.metadata_dict.get("provider_role") == "primary")
            and (change.edge_id is None or edge.edge_id == change.edge_id)
        ]
        if len(primaries) != 1:
            raise CounterfactualError("Select exactly one primary dependency using edge_id")
        primary = primaries[0]
        if primary.verification_status is not Verification.VERIFIED:
            raise CounterfactualError("Cannot replace or back up an unverified dependency")
        if change.kind is Kind.REPLACE_PRIMARY:
            self._record(source, target, relation, primary.alternative_group_id, primary.readiness, "primary", primary)
            return
        if readiness is None:
            raise CounterfactualError("A backup requires explicit readiness")
        if primary.alternative_group_id:
            if group is not None and group != primary.alternative_group_id:
                raise CounterfactualError("The selected primary belongs to another group")
            group = primary.alternative_group_id
        else:
            if group is None:
                group = f"alternative:{primary.edge_id.split(':', 1)[1]}"
            if any(edge.alternative_group_id == group for edge in candidates):
                raise CounterfactualError("A new backup cannot merge unrelated groups")
            self._record(source, primary.target_id, relation, group, primary.readiness, "primary", primary)
        self._record(source, target, relation, group, readiness, "backup")

    def apply(self, change: MitigationIntervention) -> None:
        if change.kind in {Kind.CHANGE_BACKUP_READINESS, Kind.MODIFY_ALTERNATIVE_GROUP}:
            self._change_group_or_readiness(change)
        elif change.kind is Kind.ADD_INDEPENDENT_UPSTREAM:
            _validate_fields(change, "dependency_edge", "edge_id")
            proposed = change.dependency_edge
            if (
                not proposed or proposed.semantics is not Semantics.ALTERNATIVE
                or proposed.relationship_type not in {"DEPENDS_ON", "HOSTED_IN"}
                or proposed.source_id not in self.nodes or proposed.target_id not in self.nodes
                or self.nodes[proposed.source_id].entity_type not in _PROVIDERS
                or self.nodes[proposed.target_id].entity_type not in _UPSTREAM
                or proposed.provenance in {Source.UNKNOWN, Source.INFERRED}
                or proposed.verification_status is not Verification.VERIFIED
                or "readiness" not in proposed.model_fields_set
            ):
                raise CounterfactualError("Provide a verified alternative upstream edge with explicit readiness")
            self._add_or_replace(
                change, proposed.source_id, proposed.target_id, proposed.relationship_type,
                proposed.alternative_group_id, proposed.readiness,
            )
        else:
            extra = ("readiness", "alternative_group_id") if change.kind is Kind.ADD_ELIGIBLE_BACKUP else ()
            _validate_fields(change, "service_instance_id", "provider_id", "edge_id", *extra)
            service, provider = change.service_instance_id, change.provider_id
            if (
                service not in self.nodes or self.nodes[service].entity_type is not Node.SERVICE
                or provider not in self.nodes or self.nodes[provider].entity_type not in _PROVIDERS
            ):
                raise CounterfactualError("Select an existing service and provider")
            self._add_or_replace(
                change, service, provider, "DEPENDS_ON", change.alternative_group_id, change.readiness,
            )


def _comparison(before: SimulationResult, after: SimulationResult) -> ScenarioComparison:
    down = set(before.unavailable_service_instance_ids)
    still_down = set(after.unavailable_service_instance_ids)
    uncertain = set(after.indeterminate_service_instance_ids)
    restored = tuple(sorted(down - still_down - uncertain))
    lost = tuple(sorted(still_down - down))
    reduction = before.criticality_weighted_impact - after.criticality_weighted_impact
    denominator = before.criticality_weighted_impact
    percentage = 100 * reduction / denominator if denominator else None
    reasons = []
    if restored:
        reasons.append("The modified dependencies satisfy every required group for the restored services.")
    if lost:
        reasons.append("The modified dependencies leave a required group unsatisfied for newly unavailable services.")
    if set(before.indeterminate_service_instance_ids) != uncertain:
        reasons.append("Uncertainty changed. The weighted difference alone cannot establish an improvement.")
        percentage = None
    if not reasons:
        reasons.append("The edits leave the same services unavailable and the same services indeterminate.")
    return ScenarioComparison(
        baseline=before, modified=after, impact_reduction=reduction, percentage_reduction=percentage,
        remaining_exposure=after.criticality_weighted_impact, explanation=" ".join(reasons),
        restored_service_ids=restored, newly_unavailable_service_ids=lost,
    )


class MitigationMixin:
    """Compare exactly the same failures under baseline and edited dependencies."""

    def _apply_interventions(self, request: MitigationRequest) -> GraphSnapshot:
        for scenario in request.scenario_requests:
            self._ensure_limits(self.snapshot, scenario.limits)
        editor = _Editor(self.snapshot)
        edge_limit = min(scenario.limits.max_graph_edges for scenario in request.scenario_requests)
        for intervention in request.interventions:
            editor.apply(intervention)
            if len(editor.edges) > edge_limit:
                raise ComputationLimitExceeded("Modified graph exceeds scenario edge limit")
        return self.snapshot.with_changes(edges=editor.edges.values(), evidence=editor.evidence.values())

    def apply_interventions(self, request: MitigationRequest) -> GraphSnapshot:
        """Validate, including cycle checks, before returning the isolated snapshot."""
        modified = self._apply_interventions(request)
        type(self)(modified)
        return modified

    def compare_mitigation(self, request: MitigationRequest) -> MitigationResult:
        limits = [scenario.limits for scenario in request.scenario_requests]
        deadline = perf_counter() + min(limit.max_runtime_ms for limit in limits) / 1000
        simulations_left = min(limit.max_simulation_count for limit in limits) - 2 * len(limits)
        if simulations_left < 0:
            raise ComputationLimitExceeded("Mitigation comparison exceeds simulation limit")

        def check_budget() -> int:
            remaining_ms = int(1000 * (deadline - perf_counter()))
            if remaining_ms < 1:
                raise ComputationLimitExceeded("Mitigation comparison exceeded runtime limit")
            return remaining_ms

        modified = self._apply_interventions(request)
        engine = type(self)(modified)
        comparisons = []
        evidence = set(modified.reference.evidence_ids) - set(self.snapshot.reference.evidence_ids)
        for scenario in request.scenario_requests:
            remaining = scenario.limits.model_copy(update={"max_runtime_ms": check_budget()})
            before = self.simulate(scenario.model_copy(update={"limits": remaining}))
            remaining = scenario.limits.model_copy(update={"max_runtime_ms": check_budget()})
            after = engine.simulate(scenario.model_copy(update={"limits": remaining}))
            comparisons.append(_comparison(before, after))
            evidence.update(before.evidence_ids)
            evidence.update(after.evidence_ids)
        limitations = ["Hypothetical edits give no assurance of operational readiness or deployment."]
        if any(
            pair.baseline.indeterminate_service_instance_ids != pair.modified.indeterminate_service_instance_ids
            for pair in comparisons
        ):
            limitations.append(
                "Impact deltas count known unavailable services. An indeterminate service cannot count as restored."
            )
        warnings = set()
        if simulations_left:
            bounds = ComputationLimit(
                max_simulation_count=simulations_left, max_runtime_ms=check_budget(),
                max_candidate_count=min(limit.max_candidate_count for limit in limits),
                max_path_depth=min(limit.max_path_depth for limit in limits),
                max_paths_per_service=min(limit.max_paths_per_service for limit in limits),
            )
            for finding in engine.find_common_mode_failures(limits=bounds):
                warnings.add(
                    f"{finding.service_instance_id} alternatives share {finding.shared_upstream_dependency_id}."
                )
                evidence.update(finding.evidence_ids)
        else:
            limitations.append("Simulation budget exhausted before the common-mode check.")
        check_budget()
        return MitigationResult(
            baseline_snapshot=self.snapshot.reference, modified_snapshot=modified.reference,
            comparisons=tuple(comparisons), shared_upstream_warnings=tuple(sorted(warnings)),
            evidence_ids=tuple(sorted(evidence)), assumptions=request.assumptions, limitations=tuple(limitations),
        )
