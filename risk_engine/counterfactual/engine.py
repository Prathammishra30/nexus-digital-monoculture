"""Exact, bounded counterfactual availability analysis.

The engine evaluates only declared graph semantics.  It is intentionally
offline, deterministic, and independent of mutable NetworkX state or any AI
provider.  Results are conditional on the snapshot's evidence and assumptions.
"""

from __future__ import annotations

import itertools
import time
import networkx as nx
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Sequence

from nexus_domain import (
    Assumption,
    AvailabilityRecord,
    AvailabilityStatus,
    CommonModeFinding,
    ComputationLimit,
    DependencyPathEvidence,
    DependencySemantics,
    EvidenceReference,
    GraphSnapshot,
    MinimalFailureSet,
    MinimalFailureSetSearch,
    MitigationIntervention,
    MitigationKind,
    MitigationRequest,
    MitigationResult,
    ProvenanceClassification,
    ReadinessStatus,
    ScenarioComparison,
    SimulationRequest,
    SimulationResult,
    SpofFinding,
    SystemicEdge,
    SystemicNodeKind,
    VerificationStatus,
    freeze_metadata,
    stable_edge_id,
)


from .errors import ComputationLimitExceeded, CounterfactualError, DependencyCycleError, UnknownDependencyError
from .mitigation import MitigationMixin


@dataclass(frozen=True)
class _Evaluation:
    status: AvailabilityStatus
    reason: str
    edge_ids: tuple[str, ...] = ()


_DEPENDENCY_SEMANTICS = {
    DependencySemantics.REQUIRED,
    DependencySemantics.ALTERNATIVE,
    DependencySemantics.UNKNOWN,
}
_PROVIDER_KINDS = {
    SystemicNodeKind.VENDOR,
    SystemicNodeKind.SUB_VENDOR,
    SystemicNodeKind.CLOUD_PROVIDER,
    SystemicNodeKind.REGION,
    SystemicNodeKind.AI_PROVIDER,
    SystemicNodeKind.AI_MODEL,
    SystemicNodeKind.TOOL,
}


class CounterfactualEngine(MitigationMixin):
    """Evaluate an immutable snapshot using explicit AND/OR semantics.

    A required edge is an AND condition.  Each alternative-group is an OR
    condition where a member is usable only if it is ``READY``, verified in the
    declared model, and itself available.  ``UNKNOWN`` evidence never becomes
    a guaranteed available path.
    """

    def __init__(self, snapshot: GraphSnapshot) -> None:
        # Pydantic's model_copy(update=...) intentionally skips validation.
        # Revalidate at this trust boundary before accepting a supplied graph.
        snapshot = GraphSnapshot.model_validate(snapshot.model_dump())
        self._ensure_limits(snapshot, ComputationLimit())
        self.snapshot = snapshot
        self._nodes = snapshot.node_by_id
        self._edges = snapshot.edge_by_id
        outbound: dict[str, list[SystemicEdge]] = defaultdict(list)
        inbound_ownership: dict[str, list[SystemicEdge]] = defaultdict(list)
        for edge in snapshot.edges:
            if edge.semantics in _DEPENDENCY_SEMANTICS:
                outbound[edge.source_id].append(edge)
            if edge.relationship_type == "OFFERS_SERVICE":
                inbound_ownership[edge.target_id].append(edge)
        self._outbound = {key: tuple(sorted(value, key=lambda item: item.edge_id)) for key, value in outbound.items()}
        self._ownership = {key: tuple(sorted(value, key=lambda item: item.edge_id)) for key, value in inbound_ownership.items()}
        self._validate_acyclic()

    def _validate_acyclic(self) -> None:
        """Reject cyclic declared dependency graphs rather than guessing a fixpoint."""
        graph = nx.DiGraph()
        graph.add_nodes_from(sorted(self._nodes))
        graph.add_edges_from((edge.source_id, edge.target_id) for edges in self._outbound.values() for edge in edges)
        if not nx.is_directed_acyclic_graph(graph):
            raise DependencyCycleError("dependency cycle detected in availability relationships")
        if nx.dag_longest_path_length(graph) > 200:
            raise ComputationLimitExceeded("dependency depth exceeds safe evaluation limit of 200")

    @staticmethod
    def _ensure_limits(snapshot: GraphSnapshot, limits: ComputationLimit) -> None:
        if len(snapshot.nodes) > limits.max_graph_nodes:
            raise ComputationLimitExceeded(f"snapshot node count exceeds limit {limits.max_graph_nodes}")
        if len(snapshot.edges) > limits.max_graph_edges:
            raise ComputationLimitExceeded(f"snapshot edge count exceeds limit {limits.max_graph_edges}")

    @staticmethod
    def _check_deadline(deadline: float) -> None:
        if time.perf_counter() > deadline:
            raise ComputationLimitExceeded("simulation runtime limit exceeded")

    def _evaluate(
        self,
        node_id: str,
        *,
        failed: frozenset[str],
        memo: dict[str, _Evaluation],
        visiting: set[str],
        deadline: float,
    ) -> _Evaluation:
        self._check_deadline(deadline)
        if node_id in failed:
            result = _Evaluation(AvailabilityStatus.UNAVAILABLE, "explicitly failed scenario target")
            memo[node_id] = result
            return result
        if node_id in memo:
            return memo[node_id]
        if node_id in visiting:
            raise DependencyCycleError(f"dependency cycle reached during evaluation at '{node_id}'")
        visiting.add(node_id)
        try:
            edges = self._outbound.get(node_id, ())
            if not edges:
                result = _Evaluation(AvailabilityStatus.AVAILABLE, "no declared availability dependencies")
            else:
                required = [edge for edge in edges if edge.semantics is DependencySemantics.REQUIRED]
                unknown = [edge for edge in edges if edge.semantics is DependencySemantics.UNKNOWN]
                alternatives: dict[str, list[SystemicEdge]] = defaultdict(list)
                for edge in edges:
                    if edge.semantics is DependencySemantics.ALTERNATIVE:
                        alternatives[edge.alternative_group_id or edge.edge_id].append(edge)

                checks: list[_Evaluation] = []
                for edge in required:
                    if edge.verification_status is not VerificationStatus.VERIFIED:
                        checks.append(
                            _Evaluation(
                                AvailabilityStatus.INDETERMINATE,
                                "required relationship is not verified",
                                (edge.edge_id,),
                            )
                        )
                    else:
                        child = self._evaluate(edge.target_id, failed=failed, memo=memo, visiting=visiting, deadline=deadline)
                        checks.append(_Evaluation(child.status, child.reason, (edge.edge_id,)))

                for edge in unknown:
                    checks.append(
                        _Evaluation(
                            AvailabilityStatus.INDETERMINATE,
                            "dependency semantics or evidence are unknown",
                            (edge.edge_id,),
                        )
                    )

                for group_id, group_edges in sorted(alternatives.items()):
                    candidate_checks: list[_Evaluation] = []
                    for edge in sorted(group_edges, key=lambda item: item.edge_id):
                        if edge.verification_status is not VerificationStatus.VERIFIED:
                            candidate_checks.append(
                                _Evaluation(
                                    AvailabilityStatus.INDETERMINATE,
                                    "alternative relationship is not verified",
                                    (edge.edge_id,),
                                )
                            )
                        elif edge.readiness is ReadinessStatus.NOT_READY:
                            candidate_checks.append(
                                _Evaluation(
                                    AvailabilityStatus.UNAVAILABLE,
                                    "alternative is declared not ready",
                                    (edge.edge_id,),
                                )
                            )
                        else:
                            child = self._evaluate(edge.target_id, failed=failed, memo=memo, visiting=visiting, deadline=deadline)
                            if edge.readiness is ReadinessStatus.UNKNOWN and child.status is not AvailabilityStatus.UNAVAILABLE:
                                candidate_checks.append(
                                    _Evaluation(
                                        AvailabilityStatus.INDETERMINATE,
                                        "alternative readiness is unknown",
                                        (edge.edge_id,),
                                    )
                                )
                            else:
                                candidate_checks.append(
                                    _Evaluation(child.status, child.reason, (edge.edge_id,))
                                )
                    if any(item.status is AvailabilityStatus.AVAILABLE for item in candidate_checks):
                        checks.append(_Evaluation(AvailabilityStatus.AVAILABLE, f"alternative group '{group_id}' has a ready available provider"))
                    elif any(item.status is AvailabilityStatus.INDETERMINATE for item in candidate_checks):
                        checks.append(
                            _Evaluation(
                                AvailabilityStatus.INDETERMINATE,
                                f"alternative group '{group_id}' has no proven ready provider",
                                tuple(edge_id for item in candidate_checks for edge_id in item.edge_ids),
                            )
                        )
                    else:
                        checks.append(
                            _Evaluation(
                                AvailabilityStatus.UNAVAILABLE,
                                f"all providers in alternative group '{group_id}' are unavailable or not ready",
                                tuple(edge_id for item in candidate_checks for edge_id in item.edge_ids),
                            )
                        )

                unavailable = next((item for item in checks if item.status is AvailabilityStatus.UNAVAILABLE), None)
                indeterminate = next((item for item in checks if item.status is AvailabilityStatus.INDETERMINATE), None)
                if unavailable:
                    result = unavailable
                elif indeterminate:
                    result = indeterminate
                else:
                    result = _Evaluation(AvailabilityStatus.AVAILABLE, "all declared dependency groups are available")
            memo[node_id] = result
            return result
        finally:
            visiting.remove(node_id)

    def _dependency_paths(
        self,
        service_id: str,
        failed_ids: frozenset[str],
        limits: ComputationLimit,
        deadline: float,
        memo: dict[str, _Evaluation],
    ) -> tuple[tuple[DependencyPathEvidence, ...], bool]:
        """Enumerate bounded, deterministic service-to-failure paths."""
        paths: list[DependencyPathEvidence] = []
        truncated = False

        def walk(current: str, nodes: tuple[str, ...], edges: tuple[str, ...]) -> None:
            nonlocal truncated
            self._check_deadline(deadline)
            if len(paths) >= limits.max_paths_per_service:
                truncated = True
                return
            if current in failed_ids:
                for ownership in self._ownership.get(service_id, ()):
                    if len(paths) >= limits.max_paths_per_service:
                        truncated = True
                        break
                    prefix_nodes = (ownership.source_id,) + nodes
                    prefix_edges = (ownership.edge_id,) + edges
                    evidence = sorted(
                        set(ownership.evidence_ids).union(*(self._edges[edge_id].evidence_ids for edge_id in edges))
                    )
                    paths.append(
                        DependencyPathEvidence(
                            subject_node_id=service_id,
                            failed_dependency_id=current,
                            node_ids=prefix_nodes,
                            edge_ids=prefix_edges,
                            evidence_ids=tuple(evidence),
                            explanation="Declared dependency path reaches a failed scenario target",
                        )
                    )
                if not self._ownership.get(service_id):
                    evidence = sorted(set().union(*(self._edges[edge_id].evidence_ids for edge_id in edges)))
                    paths.append(
                        DependencyPathEvidence(
                            subject_node_id=service_id,
                            failed_dependency_id=current,
                            node_ids=nodes,
                            edge_ids=edges,
                            evidence_ids=tuple(evidence),
                            explanation="Declared dependency path reaches a failed scenario target",
                        )
                    )
                return
            if len(edges) >= limits.max_path_depth:
                if self._outbound.get(current):
                    truncated = True
                return
            for edge in self._outbound.get(current, ()):
                if edge.semantics is DependencySemantics.ALTERNATIVE:
                    group = [candidate for candidate in self._outbound.get(current, ()) if candidate.semantics is DependencySemantics.ALTERNATIVE and candidate.alternative_group_id == edge.alternative_group_id]
                    if any(candidate.verification_status is not VerificationStatus.VERIFIED or (candidate.readiness is not ReadinessStatus.NOT_READY and memo[candidate.target_id].status is not AvailabilityStatus.UNAVAILABLE) for candidate in group):
                        continue
                if edge.target_id not in nodes and edge.verification_status is VerificationStatus.VERIFIED and edge.semantics is not DependencySemantics.UNKNOWN and memo[edge.target_id].status is AvailabilityStatus.UNAVAILABLE:
                    walk(edge.target_id, nodes + (edge.target_id,), edges + (edge.edge_id,))

        walk(service_id, (service_id,), ())
        return tuple(sorted(paths, key=lambda item: (item.failed_dependency_id, item.node_ids, item.edge_ids))), truncated

    @staticmethod
    def _criticality(node_metadata: dict[str, object]) -> int | None:
        value = node_metadata.get("criticality")
        if isinstance(value, bool):
            return None
        try:
            parsed = int(value) if value is not None else None
        except (TypeError, ValueError):
            return None
        return parsed if parsed is not None and 1 <= parsed <= 5 else None

    def simulate(self, request: SimulationRequest) -> SimulationResult:
        """Run one exact failure scenario without mutating the snapshot."""
        self._ensure_limits(self.snapshot, request.limits)
        if len(request.failed_dependency_ids) > request.limits.max_failed_dependencies:
            raise ComputationLimitExceeded("failed dependency count exceeds request limit")
        missing = sorted(set(request.failed_dependency_ids) - set(self._nodes))
        if missing:
            raise UnknownDependencyError("unknown failed dependency IDs: " + ", ".join(missing))
        started = time.perf_counter()
        deadline = started + request.limits.max_runtime_ms / 1_000
        failed = frozenset(request.failed_dependency_ids)
        memo: dict[str, _Evaluation] = {}
        for node_id in sorted(self._nodes):
            self._evaluate(node_id, failed=failed, memo=memo, visiting=set(), deadline=deadline)

        unavailable_services = tuple(
            node_id
            for node_id, outcome in sorted(memo.items())
            if self._nodes[node_id].entity_type is SystemicNodeKind.SERVICE
            and outcome.status is AvailabilityStatus.UNAVAILABLE
        )
        indeterminate_services = tuple(
            node_id
            for node_id, outcome in sorted(memo.items())
            if self._nodes[node_id].entity_type is SystemicNodeKind.SERVICE
            and outcome.status is AvailabilityStatus.INDETERMINATE
        )
        affected_institutions = tuple(
            sorted(
                {
                    edge.source_id
                    for service_id in unavailable_services
                    for edge in self._ownership.get(service_id, ())
                    if self._nodes[edge.source_id].entity_type is SystemicNodeKind.INSTITUTION
                }
            )
        )
        critical_services: list[str] = []
        weighted_impact = 0
        limitations: list[str] = [
            "Availability is conditional on declared snapshot dependencies and scenario assumptions; it is not a failure probability or compliance conclusion."
        ]
        for service_id in unavailable_services:
            criticality = self._criticality(self._nodes[service_id].metadata_dict)
            if criticality is None:
                limitations.append(f"Service '{service_id}' has no valid declared criticality.")
                continue
            weighted_impact += criticality
            if criticality >= request.criticality_threshold:
                critical_services.append(service_id)
        if indeterminate_services:
            limitations.append(
                f"{len(indeterminate_services)} service instance(s) are indeterminate because required semantics, evidence, or backup readiness are incomplete."
            )
        if request.duration_hours is not None:
            limitations.append("Scenario duration is recorded only; no loss, recovery, or probability forecast is calculated.")

        path_results = [self._dependency_paths(service_id, failed, request.limits, deadline, memo) for service_id in unavailable_services]
        paths = tuple(path for service_paths, _ in path_results for path in service_paths)
        if any(truncated for _, truncated in path_results):
            limitations.append("Dependency path enumeration was truncated by configured limits.")
        affected_vendors = tuple(
            node_id
            for node_id, outcome in sorted(memo.items())
            if outcome.status is AvailabilityStatus.UNAVAILABLE and self._nodes[node_id].entity_type in _PROVIDER_KINDS
        )
        evidence_ids = tuple(
            sorted(
                set(failure_evidence for node_id in failed for failure_evidence in self._nodes[node_id].evidence_ids).union(
                    *(set(path.evidence_ids) for path in paths)
                )
            )
        )
        availability = tuple(
            AvailabilityRecord(node_id=node_id, status=outcome.status, reason=outcome.reason, dependency_edge_ids=outcome.edge_ids)
            for node_id, outcome in sorted(memo.items())
        )
        elapsed = (time.perf_counter() - started) * 1_000 if request.measure_execution_time else None
        return SimulationResult(
            snapshot=self.snapshot.reference,
            failed_dependency_ids=request.failed_dependency_ids,
            criticality_threshold=request.criticality_threshold,
            duration_hours=request.duration_hours,
            affected_institution_ids=affected_institutions,
            unavailable_service_instance_ids=unavailable_services,
            indeterminate_service_instance_ids=indeterminate_services,
            affected_vendor_ids=affected_vendors,
            critical_service_instance_ids=tuple(sorted(critical_services)),
            criticality_weighted_impact=weighted_impact,
            dependency_paths=paths,
            availability=availability,
            evidence_ids=evidence_ids,
            assumptions=request.assumptions,
            limitations=tuple(sorted(set(limitations))),
            execution_time_ms=elapsed,
        )

    def find_single_points_of_failure(
        self,
        *,
        minimum_institutions: int = 2,
        criticality_threshold: int = 4,
        limits: ComputationLimit | None = None,
    ) -> tuple[SpofFinding, ...]:
        """Find modeled single failures disabling a critical service at N institutions."""
        if minimum_institutions < 1:
            raise CounterfactualError("minimum_institutions must be at least one")
        limit = limits or ComputationLimit()
        candidates = [node_id for node_id, node in self._nodes.items() if node.entity_type in _PROVIDER_KINDS]
        if len(candidates) > limit.max_candidate_count:
            raise ComputationLimitExceeded("SPOF candidate count exceeds configured limit")
        if len(candidates) > limit.max_simulation_count:
            raise ComputationLimitExceeded("SPOF simulation count exceeds configured limit")
        deadline = time.perf_counter() + limit.max_runtime_ms / 1000
        findings: list[SpofFinding] = []
        for node_id in sorted(candidates):
            self._check_deadline(deadline)
            result = self.simulate(
                SimulationRequest(
                    failed_dependency_ids=(node_id,),
                    criticality_threshold=criticality_threshold,
                    limits=limit,
                )
            )
            critical_institutions = {
                ownership.source_id
                for service_id in result.critical_service_instance_ids
                for ownership in self._ownership.get(service_id, ())
            }
            if len(critical_institutions) >= minimum_institutions:
                findings.append(
                    SpofFinding(
                        dependency_id=node_id,
                        threshold_institutions=minimum_institutions,
                        affected_institution_ids=tuple(sorted(critical_institutions)),
                        unavailable_service_instance_ids=result.critical_service_instance_ids,
                        criticality_weighted_impact=result.criticality_weighted_impact,
                        evidence_ids=result.evidence_ids,
                        limitations=result.limitations,
                    )
                )
        return tuple(sorted(findings, key=lambda item: (-len(item.affected_institution_ids), item.dependency_id)))

    def _ancestors(self, start_id: str, limits: ComputationLimit) -> set[str]:
        """Return declared dependency ancestors, bounded by path depth/count."""
        discovered: set[str] = set()
        frontier: list[tuple[str, int]] = [(start_id, 0)]
        while frontier:
            current, depth = frontier.pop(0)
            if depth >= limits.max_path_depth:
                if any(edge.target_id not in discovered for edge in self._outbound.get(current, ())):
                    raise ComputationLimitExceeded("dependency ancestor traversal exceeds configured depth")
                continue
            for edge in self._outbound.get(current, ()):
                if edge.target_id not in discovered:
                    discovered.add(edge.target_id)
                    frontier.append((edge.target_id, depth + 1))
        return discovered

    def _provider_path(
        self,
        start_id: str,
        target_id: str,
        limits: ComputationLimit,
        consequence: SimulationResult,
    ) -> DependencyPathEvidence | None:
        """Return one deterministic declared provider-to-upstream path."""
        queue: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = [(start_id, (start_id,), ())]
        visited = {start_id}
        availability = {record.node_id: record for record in consequence.availability}
        while queue:
            current, nodes, edge_ids = queue.pop(0)
            if current == target_id:
                evidence = tuple(sorted(set().union(*(set(self._edges[item].evidence_ids) for item in edge_ids))))
                return DependencyPathEvidence(
                    subject_node_id=start_id,
                    failed_dependency_id=target_id,
                    node_ids=nodes,
                    edge_ids=edge_ids,
                    evidence_ids=evidence,
                    explanation="Declared provider path reaches a shared upstream dependency",
                )
            if len(edge_ids) >= limits.max_path_depth:
                continue
            for edge in self._outbound.get(current, ()):
                if edge.edge_id in availability[current].dependency_edge_ids and edge.target_id not in visited and availability[edge.target_id].status is AvailabilityStatus.UNAVAILABLE:
                    visited.add(edge.target_id)
                    queue.append((edge.target_id, nodes + (edge.target_id,), edge_ids + (edge.edge_id,)))
        return None

    def find_common_mode_failures(
        self,
        *,
        limits: ComputationLimit | None = None,
    ) -> tuple[CommonModeFinding, ...]:
        """Detect modeled alternatives that fail together through shared upstreams.

        A shared ancestor is returned only if exact simulation of that ancestor
        makes the relevant service unavailable.  This avoids equating mere
        topology overlap with a proven single point of failure.
        """
        limit = limits or ComputationLimit()
        findings: list[CommonModeFinding] = []
        seen: set[tuple[str, str, str, str]] = set()
        deadline = time.perf_counter() + limit.max_runtime_ms / 1000
        simulations = 0
        for service_id, node in sorted(self._nodes.items()):
            if node.entity_type is not SystemicNodeKind.SERVICE:
                continue
            groups: dict[str, list[SystemicEdge]] = defaultdict(list)
            for edge in self._outbound.get(service_id, ()):
                if edge.semantics is DependencySemantics.ALTERNATIVE:
                    groups[edge.alternative_group_id or edge.edge_id].append(edge)
            for group_edges in groups.values():
                def role_order(item: SystemicEdge) -> tuple[int, str]:
                    role = item.metadata_dict.get("provider_role")
                    return ({"primary": 0, "backup": 1}.get(role, 2), item.edge_id)

                for first, second in itertools.combinations(sorted(group_edges, key=role_order), 2):
                    self._check_deadline(deadline)
                    if any(edge.readiness is not ReadinessStatus.READY or edge.verification_status is not VerificationStatus.VERIFIED for edge in (first, second)):
                        continue
                    first_ancestors = self._ancestors(first.target_id, limit)
                    second_ancestors = self._ancestors(second.target_id, limit)
                    shared = sorted(first_ancestors.intersection(second_ancestors) - {first.target_id, second.target_id})
                    if len(shared) > limit.max_candidate_count:
                        raise ComputationLimitExceeded("common-mode candidate count exceeds configured limit")
                    for upstream_id in shared:
                        self._check_deadline(deadline)
                        simulations += 1
                        if simulations > limit.max_simulation_count:
                            raise ComputationLimitExceeded("common-mode simulation count exceeds configured limit")
                        consequence = self.simulate(SimulationRequest(failed_dependency_ids=(upstream_id,), limits=limit))
                        if service_id not in consequence.unavailable_service_instance_ids:
                            continue
                        statuses = {item.node_id: item.status for item in consequence.availability}
                        if any(statuses[provider] is not AvailabilityStatus.UNAVAILABLE for provider in (first.target_id, second.target_id)):
                            continue
                        primary_path = self._provider_path(first.target_id, upstream_id, limit, consequence)
                        backup_path = self._provider_path(second.target_id, upstream_id, limit, consequence)
                        if primary_path is None or backup_path is None:
                            continue
                        key = (service_id, first.target_id, second.target_id, upstream_id)
                        if key in seen:
                            continue
                        seen.add(key)
                        findings.append(
                            CommonModeFinding(
                                service_instance_id=service_id,
                                primary_provider_id=first.target_id,
                                backup_provider_id=second.target_id,
                                shared_upstream_dependency_id=upstream_id,
                                primary_path=primary_path,
                                backup_path=backup_path,
                                readiness_assumptions=(
                                    f"{first.target_id} readiness={first.readiness.value}",
                                    f"{second.target_id} readiness={second.readiness.value}",
                                ),
                                consequence=consequence,
                                evidence_ids=tuple(
                                    sorted(
                                        set(primary_path.evidence_ids)
                                        .union(backup_path.evidence_ids)
                                        .union(consequence.evidence_ids)
                                    )
                                ),
                                limitations=consequence.limitations,
                            )
                        )
        return tuple(
            sorted(
                findings,
                key=lambda item: (
                    item.service_instance_id,
                    item.primary_provider_id,
                    item.backup_provider_id,
                    item.shared_upstream_dependency_id,
                ),
            )
        )

    def minimal_failure_sets(
        self,
        target_service_instance_id: str,
        *,
        limits: ComputationLimit | None = None,
    ) -> MinimalFailureSetSearch:
        """Find singleton/pair (or bounded larger) minimal failure sets exactly.

        The result is explicitly limited to the explored ancestor set and the
        configured combination size; it does not claim global minimality beyond
        those bounds.
        """
        limit = limits or ComputationLimit()
        target = self._nodes.get(target_service_instance_id)
        if target is None:
            raise UnknownDependencyError(f"unknown target service '{target_service_instance_id}'")
        if target.entity_type is not SystemicNodeKind.SERVICE:
            raise CounterfactualError("minimal failure set target must be a service instance")
        try:
            all_ancestors = self._ancestors(target_service_instance_id, limit)
        except ComputationLimitExceeded as exc:
            return MinimalFailureSetSearch(findings=(), search_completed=False, limitations=(str(exc),), search_limits=limit)
        candidates = sorted(
            node_id for node_id in all_ancestors if self._nodes[node_id].entity_type in _PROVIDER_KINDS
        )
        truncated = False
        if len(candidates) > limit.max_candidate_count:
            candidates = candidates[: limit.max_candidate_count]
            truncated = True
        started = time.perf_counter()
        simulations = 0
        cache: dict[tuple[str, ...], SimulationResult] = {}

        def evaluate(failures: tuple[str, ...]) -> SimulationResult:
            nonlocal simulations, truncated
            if failures in cache:
                return cache[failures]
            if simulations >= limit.max_simulation_count or (time.perf_counter() - started) * 1_000 > limit.max_runtime_ms:
                truncated = True
                raise ComputationLimitExceeded("minimal failure set search budget exhausted")
            simulations += 1
            result = self.simulate(
                SimulationRequest(
                    failed_dependency_ids=failures,
                    criticality_threshold=4,
                    limits=limit,
                )
            )
            cache[failures] = result
            return result

        results: list[MinimalFailureSet] = []
        known_minimal: list[frozenset[str]] = []
        try:
            for size in range(1, limit.max_failure_set_size + 1):
                for combo in itertools.combinations(candidates, size):
                    combo_set = frozenset(combo)
                    if any(existing.issubset(combo_set) for existing in known_minimal):
                        continue
                    consequence = evaluate(combo)
                    if target_service_instance_id not in consequence.unavailable_service_instance_ids:
                        continue
                    is_minimal = True
                    for subset_size in range(1, size):
                        for subset in itertools.combinations(combo, subset_size):
                            if target_service_instance_id in evaluate(subset).unavailable_service_instance_ids:
                                is_minimal = False
                                break
                        if not is_minimal:
                            break
                    if not is_minimal:
                        continue
                    known_minimal.append(combo_set)
                    paths = tuple(
                        path for path in consequence.dependency_paths if path.subject_node_id == target_service_instance_id
                    )
                    results.append(
                        MinimalFailureSet(
                            target_service_instance_id=target_service_instance_id,
                            failed_dependency_ids=combo,
                            cardinality=len(combo),
                            supporting_paths=paths,
                            consequence=consequence,
                            evidence_ids=consequence.evidence_ids,
                            search_completed=False,  # set consistently below once bounded search ends
                            search_limits=limit,
                            limitations=(
                                "Minimality is established only within the configured ancestor set and failure-set size.",
                            ),
                        )
                    )
        except ComputationLimitExceeded:
            truncated = True
        completed = not truncated
        finalized: list[MinimalFailureSet] = []
        for item in results:
            limitations = set(item.limitations)
            if not completed:
                limitations.add("Search was truncated by candidate, simulation, or runtime limits.")
            finalized.append(
                item.model_copy(update={"search_completed": completed, "limitations": tuple(sorted(limitations))})
            )
        return MinimalFailureSetSearch(
            findings=tuple(sorted(finalized, key=lambda item: (item.cardinality, item.failed_dependency_ids))),
            search_completed=completed,
            limitations=("Search was truncated by candidate, simulation, or runtime limits.",) if truncated else (),
            search_limits=limit,
        )
