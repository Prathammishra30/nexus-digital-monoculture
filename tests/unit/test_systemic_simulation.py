"""Adversarial scenario replay and three-valued dependency semantics."""

from concurrent.futures import ThreadPoolExecutor
from itertools import count
from types import SimpleNamespace

import pytest

import risk_engine.counterfactual.engine as engine_module
from nexus_domain import (
    Assumption,
    AvailabilityStatus,
    ComputationLimit,
    DependencySemantics,
    ReadinessStatus,
    SimulationRequest,
    SystemicNodeKind,
    VerificationStatus,
)
from risk_engine.counterfactual import (
    ComputationLimitExceeded,
    CounterfactualEngine,
    DependencyCycleError,
    UnknownDependencyError,
)
from tests.systemic_fixtures import (
    ai_provider_snapshot,
    alternative_upstream_snapshot,
    correlated_backup_snapshot,
    cyclic_snapshot,
    edge,
    independent_backup_snapshot,
    mandatory_vendor_snapshot,
    node,
    owns,
    region_failure_snapshot,
    snapshot,
    unknown_readiness_snapshot,
)


def simulate(graph, *failed, **kwargs):
    return CounterfactualEngine(graph).simulate(SimulationRequest(failed_dependency_ids=failed, **kwargs))


def assert_resolvable(graph, result):
    available_evidence = {item.evidence_id for item in graph.evidence}
    nodes, edges = graph.node_by_id, graph.edge_by_id
    assert result.snapshot == graph.reference
    assert result.evidence_ids and set(result.evidence_ids) <= available_evidence
    assert set(result.unavailable_service_instance_ids) <= set(nodes)
    assert set(result.indeterminate_service_instance_ids) <= set(nodes)
    for record in result.availability:
        assert record.node_id in nodes
        assert set(record.dependency_edge_ids) <= set(edges)
    for path in result.dependency_paths:
        assert path.node_ids[-1] == path.failed_dependency_id
        assert path.failed_dependency_id in result.failed_dependency_ids
        assert path.subject_node_id in path.node_ids
        assert path.evidence_ids and set(path.evidence_ids) <= available_evidence
        assert len(path.edge_ids) == len(path.node_ids) - 1
        for key, source, target in zip(path.edge_ids, path.node_ids, path.node_ids[1:]):
            link = edges[key]
            assert (link.source_id, link.target_id) == (source, target)
            assert set(link.evidence_ids) <= set(path.evidence_ids)


def test_region_failure_propagates_only_on_declared_required_path():
    graph = region_failure_snapshot()
    result = simulate(graph, "region:west", criticality_threshold=5)
    assert result.affected_institution_ids == ("institution:alpha",)
    assert result.unavailable_service_instance_ids == ("service:alpha-atm",)
    assert result.criticality_weighted_impact == 4
    assert not result.critical_service_instance_ids
    assert result.dependency_paths[0].node_ids == (
        "institution:alpha", "service:alpha-atm", "vendor:atm", "region:west"
    )
    assert_resolvable(graph, result)


def test_disjoint_services_at_one_institution_multiple_paths_and_overlapping_failures():
    graph = snapshot(
        [
            node("institution:i", SystemicNodeKind.INSTITUTION),
            node("service:a", SystemicNodeKind.SERVICE, criticality=5),
            node("service:b", SystemicNodeKind.SERVICE, criticality=2),
            node("vendor:a", SystemicNodeKind.VENDOR),
            node("vendor:b", SystemicNodeKind.VENDOR),
            node("sub_vendor:c", SystemicNodeKind.SUB_VENDOR),
        ],
        [
            owns("institution:i", "service:a"),
            owns("institution:i", "service:b"),
            edge("service:a", "vendor:a"),
            edge("service:a", "vendor:b"),
            edge("service:b", "vendor:b"),
            edge("vendor:a", "sub_vendor:c"),
            edge("vendor:b", "sub_vendor:c"),
        ],
    )
    result = simulate(graph, "sub_vendor:c", "vendor:a", "vendor:a")
    assert result.affected_institution_ids == ("institution:i",)
    assert result.unavailable_service_instance_ids == ("service:a", "service:b")
    assert result.critical_service_instance_ids == ("service:a",)
    assert result.criticality_weighted_impact == 7
    assert set(result.affected_vendor_ids) == {"vendor:a", "vendor:b", "sub_vendor:c"}
    assert {p.subject_node_id for p in result.dependency_paths} == {"service:a", "service:b"}
    assert_resolvable(graph, result)
    assert result == simulate(graph, "vendor:a", "sub_vendor:c")


@pytest.mark.parametrize(
    ("fixture", "failures", "expected"),
    [
        (independent_backup_snapshot, ("vendor:primary",), AvailabilityStatus.AVAILABLE),
        (independent_backup_snapshot, ("vendor:backup", "vendor:primary"), AvailabilityStatus.UNAVAILABLE),
        (unknown_readiness_snapshot, ("vendor:primary",), AvailabilityStatus.INDETERMINATE),
        (unknown_readiness_snapshot, ("vendor:backup",), AvailabilityStatus.AVAILABLE),
        (unknown_readiness_snapshot, ("vendor:backup", "vendor:primary"), AvailabilityStatus.UNAVAILABLE),
        (correlated_backup_snapshot, ("cloud:shared",), AvailabilityStatus.UNAVAILABLE),
        (alternative_upstream_snapshot, ("cloud:shared",), AvailabilityStatus.AVAILABLE),
        (alternative_upstream_snapshot, ("cloud:shared", "cloud:independent"), AvailabilityStatus.UNAVAILABLE),
    ],
)
def test_alternatives_require_a_ready_path_and_an_available_upstream(fixture, failures, expected):
    graph = fixture()
    result = simulate(graph, *failures)
    records = {item.node_id: item.status for item in result.availability}
    assert records["service:alpha-upi"] == expected
    assert result.criticality_weighted_impact == (5 if expected == AvailabilityStatus.UNAVAILABLE else 0)
    assert_resolvable(graph, result)


def test_known_unready_backup_cannot_rescue_a_service():
    graph = independent_backup_snapshot()
    unready = edge(
        "service:alpha-upi",
        "vendor:backup",
        semantics=DependencySemantics.ALTERNATIVE,
        group="alt:alpha-upi",
        readiness=ReadinessStatus.NOT_READY,
        metadata={"provider_role": "backup"},
    )
    modified = snapshot(graph.nodes, [unready if e.target_id == "vendor:backup" else e for e in graph.edges])
    result = simulate(modified, "vendor:primary")
    assert result.unavailable_service_instance_ids == ("service:alpha-upi",)
    assert not result.indeterminate_service_instance_ids
    assert_resolvable(modified, result)


@pytest.mark.parametrize(
    "uncertainty",
    [
        {"verification": VerificationStatus.UNVERIFIED},
        {"verification": VerificationStatus.UNKNOWN},
        {"semantics": DependencySemantics.UNKNOWN},
    ],
)
def test_unknown_required_information_never_becomes_certain_availability_or_a_proven_path(uncertainty):
    graph = snapshot(
        [
            node("service:a", SystemicNodeKind.SERVICE, criticality=4),
            node("vendor:known", SystemicNodeKind.VENDOR),
            node("vendor:uncertain", SystemicNodeKind.VENDOR),
            node("vendor:other", SystemicNodeKind.VENDOR),
        ],
        [edge("service:a", "vendor:known"), edge("service:a", "vendor:uncertain", **uncertainty)],
    )
    for target in ("vendor:uncertain", "vendor:other"):
        result = simulate(graph, target)
        assert result.indeterminate_service_instance_ids == ("service:a",)
        assert not result.unavailable_service_instance_ids
        assert result.limitations
    both = simulate(graph, "vendor:known", "vendor:uncertain")
    assert both.unavailable_service_instance_ids == ("service:a",)
    assert {p.failed_dependency_id for p in both.dependency_paths} == {"vendor:known"}


def test_synthetic_ai_dependency_fallback_requires_risk_engine():
    graph = ai_provider_snapshot()
    result = simulate(graph, "ai_provider:external-llm")
    status = {item.node_id: item.status for item in result.availability}
    assert status["agent:cortex"] == status["tool:report-generation"] == AvailabilityStatus.AVAILABLE
    assert status["ai_provider:external-llm"] == AvailabilityStatus.UNAVAILABLE
    lost_both = simulate(graph, "ai_provider:external-llm", "tool:offline-deterministic")
    assert {r.node_id: r.status for r in lost_both.availability}["agent:cortex"] == AvailabilityStatus.UNAVAILABLE
    lost_risk = simulate(graph, "tool:risk-engine")
    down = {item.node_id for item in lost_risk.availability if item.status == AvailabilityStatus.UNAVAILABLE}
    assert down == {"agent:cortex", "tool:report-generation", "tool:risk-engine"}
    assert not lost_risk.affected_institution_ids
    assert_resolvable(graph, lost_risk)


def test_concurrency_does_not_contaminate_requests_or_snapshot():
    graph = correlated_backup_snapshot()
    original = graph.model_dump_json()
    engine = CounterfactualEngine(graph)
    requests = [
        SimulationRequest(failed_dependency_ids=(dependency,))
        for dependency in ("cloud:shared", "vendor:primary", "vendor:backup")
    ]
    expected = [engine.simulate(request) for request in requests]
    with ThreadPoolExecutor(max_workers=6) as pool:
        actual = list(pool.map(engine.simulate, requests * 10))
    assert actual == expected * 10
    assert graph.model_dump_json() == original


def test_telemetry_does_not_affect_result_identity_and_duration_is_context_only():
    graph = mandatory_vendor_snapshot()
    assumption = Assumption(assumption_id="assumption:test", statement="Static dependency graph", source="test")
    plain = simulate(graph, "vendor:primary", assumptions=(assumption,))
    timed = simulate(graph, "vendor:primary", assumptions=(assumption,), measure_execution_time=True)
    assert timed.execution_time_ms is not None and timed.execution_time_ms >= 0
    assert plain.execution_time_ms is None
    assert timed.semantic_hash == plain.semantic_hash
    assert timed.simulation_id == plain.simulation_id
    assert assumption in timed.assumptions
    long_run = simulate(graph, "vendor:primary", duration_hours=48)
    assert long_run.criticality_weighted_impact == plain.criticality_weighted_impact == 5


def test_cycle_rejected_without_entering_availability_recursion():
    with pytest.raises(DependencyCycleError, match="(?i)cycl"):
        CounterfactualEngine(cyclic_snapshot())


def test_unknown_target_rejected_before_partial_results():
    with pytest.raises(UnknownDependencyError):
        simulate(mandatory_vendor_snapshot(), "vendor:primary", "vendor:missing")


@pytest.mark.parametrize(
    "limit",
    [
        {"max_failed_dependencies": 1},
        {"max_graph_nodes": 3},
        {"max_graph_edges": 2},
    ],
)
def test_simulation_size_limits(limit):
    with pytest.raises(ComputationLimitExceeded):
        simulate(independent_backup_snapshot(), "vendor:primary", "vendor:backup", limits=ComputationLimit(**limit))


def test_bounded_paths_preserve_exact_impact_and_warn_about_truncation():
    graph = correlated_backup_snapshot()
    result = simulate(graph, "cloud:shared", limits=ComputationLimit(max_paths_per_service=1))
    assert result.criticality_weighted_impact == 5
    assert len(result.dependency_paths) == 1
    assert any("path" in text.lower() for text in result.limitations)
    assert_resolvable(graph, result)


def test_satisfied_alternative_group_cannot_explain_an_unrelated_mandatory_failure():
    base = independent_backup_snapshot()
    graph = snapshot(
        (*base.nodes, node("vendor:required", SystemicNodeKind.VENDOR)),
        (*base.edges, edge("service:alpha-upi", "vendor:required")),
    )
    result = simulate(graph, "vendor:primary", "vendor:required")
    assert result.unavailable_service_instance_ids == ("service:alpha-upi",)
    assert {p.failed_dependency_id for p in result.dependency_paths} == {"vendor:required"}


def test_path_cap_applies_even_with_multiple_ownership_records():
    base = mandatory_vendor_snapshot()
    graph = snapshot(
        (*base.nodes, node("institution:beta", SystemicNodeKind.INSTITUTION)),
        (*base.edges, owns("institution:beta", "service:alpha-cbs")),
    )
    result = simulate(graph, "vendor:primary", limits=ComputationLimit(max_paths_per_service=1))
    assert len(result.dependency_paths) == 1
    assert any("path" in text.lower() for text in result.limitations)
    assert result.affected_institution_ids == ("institution:alpha", "institution:beta")
    assert result.criticality_weighted_impact == 5


def test_depth_cap_counts_dependency_edges_and_includes_a_target_at_the_limit():
    graph = region_failure_snapshot()
    short = simulate(graph, "region:west", limits=ComputationLimit(max_path_depth=1))
    exact = simulate(graph, "region:west", limits=ComputationLimit(max_path_depth=2))
    assert short.criticality_weighted_impact == exact.criticality_weighted_impact == 4
    assert not short.dependency_paths
    assert any("path" in text.lower() for text in short.limitations)
    assert len(exact.dependency_paths) == 1
    assert_resolvable(graph, exact)


def test_deadline_failure_is_explicit_without_timing_assumptions(monkeypatch):
    # Replace only the local module clock so this test never depends on load.
    clock = SimpleNamespace(perf_counter=count(step=1.0).__next__)
    monkeypatch.setattr(engine_module, "time", clock)
    with pytest.raises(ComputationLimitExceeded):
        simulate(mandatory_vendor_snapshot(), "vendor:primary", limits=ComputationLimit(max_runtime_ms=1))
