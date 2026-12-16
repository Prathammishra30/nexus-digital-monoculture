"""Independent expectations for isolated edits and replay across scenarios."""

import pytest

from nexus_domain import (
    ComputationLimit,
    DependencySemantics,
    MitigationIntervention,
    MitigationKind as Kind,
    MitigationRequest,
    MitigationResult,
    ProvenanceClassification,
    ReadinessStatus as Readiness,
    SimulationRequest,
    SystemicNodeKind as Node,
    VerificationStatus as Verification,
)
from risk_engine import CounterfactualEngine
from risk_engine.counterfactual import ComputationLimitExceeded, CounterfactualError, DependencyCycleError
from tests.systemic_fixtures import (
    correlated_backup_snapshot,
    edge,
    independent_backup_snapshot,
    mandatory_vendor_snapshot,
    node,
    owns,
    snapshot,
    unknown_readiness_snapshot,
)


SERVICE = "service:alpha-cbs"
PRIMARY = "vendor:primary"
BACKUP = "vendor:backup"
SHARED = "cloud:shared"


def _request(*changes, targets=(PRIMARY,), limits=None):
    return MitigationRequest(
        interventions=changes,
        scenario_requests=tuple(
            SimulationRequest(failed_dependency_ids=(target,), limits=limits or ComputationLimit())
            for target in targets
        ),
    )


def _backup(**changes):
    fields = dict(
        kind=Kind.ADD_ELIGIBLE_BACKUP, service_instance_id=SERVICE, provider_id=BACKUP,
        readiness=Readiness.READY, note="SYNTHETIC backup",
    )
    return MitigationIntervention(**{**fields, **changes})


def _base(*, more_nodes=(), more_edges=()):
    graph = mandatory_vendor_snapshot()
    return snapshot(
        (*graph.nodes, node(BACKUP, Node.VENDOR), *more_nodes),
        (*graph.edges, *more_edges),
    )


def test_isolated_backup_replay_and_evidence():
    graph = _base()
    original = graph.model_dump_json()
    engine = CounterfactualEngine(graph)
    request = _request(_backup(), targets=(PRIMARY, BACKUP))
    modified = engine.apply_interventions(request)
    result = engine.compare_mitigation(request)
    assert result == engine.compare_mitigation(request)
    assert MitigationResult.model_validate_json(result.model_dump_json()) == result
    assert graph.model_dump_json() == original
    assert result.baseline_snapshot == graph.reference
    assert result.modified_snapshot == modified.reference
    assert result.modified_snapshot.owner_id == graph.owner_id
    assert result.modified_snapshot.snapshot_hash != graph.snapshot_hash
    new_evidence = set(modified.reference.evidence_ids) - set(graph.reference.evidence_ids)
    assert len(new_evidence) == 2
    assert new_evidence <= set(result.evidence_ids) <= set(modified.reference.evidence_ids)
    assert all(ref.source_path.startswith("hypothetical:") for ref in modified.evidence
               if ref.evidence_id in new_evidence)
    first, second = result.comparisons
    assert first.baseline.affected_institution_ids == ("institution:alpha",)
    assert first.modified.affected_institution_ids == ()
    assert first.restored_service_ids == (SERVICE,)
    assert first.impact_reduction == 5 and first.remaining_exposure == 0
    assert first.percentage_reduction == 100
    assert second.impact_reduction == 0 and second.percentage_reduction is None
    assert not result.shared_upstream_warnings


@pytest.mark.parametrize("readiness", [Readiness.UNKNOWN, Readiness.NOT_READY])
def test_uncertain_or_not_ready_backup_never_claims_restoration(readiness):
    engine = CounterfactualEngine(_base())
    result = engine.compare_mitigation(_request(_backup(readiness=readiness))).comparisons[0]
    assert result.restored_service_ids == ()
    if readiness is Readiness.UNKNOWN:
        assert result.modified.indeterminate_service_instance_ids == (SERVICE,)
        assert result.percentage_reduction is None
        assert "uncertainty" in result.explanation.lower()
    else:
        assert result.modified.unavailable_service_instance_ids == (SERVICE,)
        assert result.impact_reduction == result.percentage_reduction == 0


def test_correlated_backup_works_for_direct_failure_and_fails_for_shared_cloud():
    engine = CounterfactualEngine(_base(
        more_nodes=(node(SHARED, Node.CLOUD_PROVIDER),),
        more_edges=(edge(PRIMARY, SHARED), edge(BACKUP, SHARED)),
    ))
    result = engine.compare_mitigation(_request(_backup(), targets=(PRIMARY, SHARED)))
    assert any(SHARED in message for message in result.shared_upstream_warnings)
    direct, correlated = result.comparisons
    assert direct.restored_service_ids == (SERVICE,)
    assert correlated.impact_reduction == 0 and correlated.remaining_exposure == 5
    assert len(correlated.modified.dependency_paths) == 2


def test_replacement_exposes_scenario_regression_and_signed_percentage():
    other = "service:beta-atm"
    engine = CounterfactualEngine(_base(
        more_nodes=(node("institution:beta", Node.INSTITUTION), node(other, Node.SERVICE, criticality=2)),
        more_edges=(owns("institution:beta", other), edge(other, BACKUP)),
    ))
    change = MitigationIntervention(
        kind=Kind.REPLACE_PRIMARY, service_instance_id=SERVICE,
        provider_id=BACKUP, note="SYNTHETIC provider replacement",
    )
    result = engine.compare_mitigation(_request(change, targets=(PRIMARY, BACKUP)))
    improvement, regression = result.comparisons
    assert improvement.impact_reduction == 5
    assert regression.newly_unavailable_service_ids == (SERVICE,)
    assert regression.baseline.criticality_weighted_impact == 2
    assert regression.modified.criticality_weighted_impact == 7
    assert regression.impact_reduction == -5
    assert regression.percentage_reduction == -250


def test_upstream_edit_preserves_service_only_when_the_alternative_path_survives():
    graph = correlated_backup_snapshot()
    spare = node("cloud:spare", Node.CLOUD_PROVIDER)
    engine = CounterfactualEngine(snapshot((*graph.nodes, spare), graph.edges))
    alternate = edge(
        BACKUP, spare.node_id, semantics=DependencySemantics.ALTERNATIVE,
        group="alternative:hosting", readiness=Readiness.READY,
    )
    change = MitigationIntervention(
        kind=Kind.ADD_INDEPENDENT_UPSTREAM, dependency_edge=alternate,
        note="SYNTHETIC serving path",
    )
    result = engine.compare_mitigation(_request(change, targets=(SHARED,)))
    assert result.comparisons[0].restored_service_ids == ("service:alpha-upi",)
    assert not result.shared_upstream_warnings


def test_cycle_introduced_by_upstream_rejected():
    graph = _base(
        more_nodes=(node(SHARED, Node.CLOUD_PROVIDER),),
        more_edges=(edge(PRIMARY, SHARED), edge(BACKUP, PRIMARY)),
    )
    cyclic = edge(PRIMARY, BACKUP, semantics=DependencySemantics.ALTERNATIVE, group="alternative:a")
    change = MitigationIntervention(
        kind=Kind.ADD_INDEPENDENT_UPSTREAM, dependency_edge=cyclic, note="SYNTHETIC cycle",
    )
    with pytest.raises(DependencyCycleError):
        CounterfactualEngine(graph).compare_mitigation(_request(change))


def test_backup_readiness_is_an_explicit_edit():
    graph = unknown_readiness_snapshot()
    backup = next(item for item in graph.edges if item.target_id == BACKUP)
    update = MitigationIntervention(
        kind=Kind.CHANGE_BACKUP_READINESS, edge_id=backup.edge_id,
        readiness=Readiness.READY, note="SYNTHETIC new readiness assumption",
    )
    comparison = CounterfactualEngine(graph).compare_mitigation(_request(update)).comparisons[0]
    assert comparison.baseline.indeterminate_service_instance_ids == ("service:alpha-upi",)
    assert not comparison.modified.indeterminate_service_instance_ids
    assert not comparison.modified.unavailable_service_instance_ids
    assert comparison.percentage_reduction is None


def test_group_split_makes_both_providers_required():
    graph = independent_backup_snapshot()
    backup = next(item for item in graph.edges if item.target_id == BACKUP)
    update = MitigationIntervention(
        kind=Kind.MODIFY_ALTERNATIVE_GROUP, edge_id=backup.edge_id,
        alternative_group_id="alternative:other", note="SYNTHETIC separate requirement",
    )
    change = CounterfactualEngine(graph).compare_mitigation(_request(update)).comparisons[0]
    assert change.newly_unavailable_service_ids == ("service:alpha-upi",)
    assert change.impact_reduction == -5 and change.percentage_reduction is None


@pytest.mark.parametrize("kwargs", [
    {"service_instance_id": "institution:alpha"}, {"provider_id": SERVICE},
    {"provider_id": PRIMARY}, {"provider_id": "vendor:absent"}, {"readiness": None},
    {"edge_id": "edge:absent"}, {"dependency_edge": edge(PRIMARY, BACKUP)},
    {"alternative_group_id": "  "}, {"alternative_group_id": "bad/path"},
])
def test_invalid_edits_are_rejected(kwargs):
    with pytest.raises(CounterfactualError):
        CounterfactualEngine(_base()).compare_mitigation(_request(_backup(**kwargs)))


def test_ambiguous_provider_requires_selection_and_preserves_other_requirements():
    second = "vendor:second"
    graph = _base(more_nodes=(node(second, Node.VENDOR),), more_edges=(edge(SERVICE, second),))
    engine = CounterfactualEngine(graph)
    with pytest.raises(CounterfactualError):
        engine.compare_mitigation(_request(_backup()))
    selected = next(item.edge_id for item in graph.edges if item.target_id == PRIMARY)
    result = engine.compare_mitigation(_request(_backup(edge_id=selected), targets=(PRIMARY, second)))
    assert [change.impact_reduction for change in result.comparisons] == [5, 0]


def test_unverified_edge_cannot_become_verified_during_mitigation():
    graph = _base()
    unknown = edge(SERVICE, PRIMARY, verification=Verification.UNVERIFIED)
    ownership = next(item for item in graph.edges if item.target_id == SERVICE)
    engine = CounterfactualEngine(snapshot(graph.nodes, (ownership, unknown)))
    with pytest.raises(CounterfactualError):
        engine.compare_mitigation(_request(_backup()))


def test_inferred_provider_cannot_become_a_verified_hypothetical_backup():
    graph = mandatory_vendor_snapshot()
    proposed = node(BACKUP, Node.VENDOR).model_copy(update={
        "provenance": ProvenanceClassification.INFERRED,
        "verification_status": Verification.UNVERIFIED,
        "synthetic": False,
    })
    engine = CounterfactualEngine(snapshot((*graph.nodes, proposed), graph.edges))
    with pytest.raises(CounterfactualError, match="inferred"):
        engine.compare_mitigation(_request(_backup()))


def test_invalid_upstream_cannot_overwrite_existing_evidence():
    graph = correlated_backup_snapshot()
    # An existing provider-to-cloud edge is mandatory and cannot double as its own fallback.
    proposed = next(item for item in graph.edges if item.source_id == BACKUP)
    change = MitigationIntervention(
        kind=Kind.ADD_INDEPENDENT_UPSTREAM, dependency_edge=proposed, note="SYNTHETIC rejected change",
    )
    with pytest.raises(CounterfactualError):
        CounterfactualEngine(graph).compare_mitigation(_request(change))


def test_comparison_budgets_count_both_sides_of_each_scenario():
    engine = CounterfactualEngine(_base())
    with pytest.raises(ComputationLimitExceeded):
        engine.compare_mitigation(_request(
            _backup(), targets=(PRIMARY, BACKUP), limits=ComputationLimit(max_simulation_count=3),
        ))
    bounded = engine.compare_mitigation(_request(_backup(), limits=ComputationLimit(max_simulation_count=2)))
    assert any("budget exhausted" in message for message in bounded.limitations)
    with pytest.raises(ComputationLimitExceeded, match="Modified graph"):
        engine.compare_mitigation(_request(_backup(), limits=ComputationLimit(max_graph_edges=2)))
