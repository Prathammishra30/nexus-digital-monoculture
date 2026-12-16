"""Boundary tests for immutable snapshots and serializable simulation contracts."""

import json

import pytest
from pydantic import ValidationError

from discovery_engine.institution_register import (
    SAMPLE_REGISTER_PATH,
    load_institution_vendor_register,
    load_register_into_graph,
    load_sample_register_into_memory,
)
from graph import GraphSnapshotError, NetworkXGraphStore, snapshot_from_store
from nexus_domain import (
    DependencySemantics,
    EvidenceReference,
    GraphSnapshot,
    ProvenanceClassification,
    ReadinessStatus,
    SimulationRequest,
    SimulationResult,
    SystemicEdge,
    VerificationStatus,
)
from risk_engine.counterfactual import CounterfactualEngine
from tests.systemic_fixtures import independent_backup_snapshot, mandatory_vendor_snapshot


def test_register_order_and_exact_duplicates_do_not_change_semantics():
    register = load_institution_vendor_register(SAMPLE_REGISTER_PATH)
    original = NetworkXGraphStore()
    copy = NetworkXGraphStore()
    load_register_into_graph(register, original)
    register.records.reverse()
    register.records.extend(register.records[:7])
    load_register_into_graph(register, copy)

    left, right = snapshot_from_store(original), snapshot_from_store(copy)
    assert len(left.nodes) == 90 and len(left.edges) == 112
    assert left == right
    assert {item.provenance for item in (*left.nodes, *left.edges)} == {ProvenanceClassification.SYNTHETIC}
    assert all(n.synthetic for n in left.nodes)
    for edge in left.edges:
        if edge.relationship_type == "HOSTED_IN":
            assert edge.verification_status == VerificationStatus.UNVERIFIED
            assert edge.semantics != DependencySemantics.REQUIRED
    request = SimulationRequest(failed_dependency_ids=("vendor:shared-tsp-c",))
    assert CounterfactualEngine(left).simulate(request) == CounterfactualEngine(right).simulate(request)


def test_parallel_provenance_keeps_both_relationships_and_preserves_idempotence():
    store = NetworkXGraphStore()
    store.upsert_node("vendor:a", "vendor", "A")
    store.upsert_node("vendor:b", "vendor", "B")
    for provenance in ("DECLARED", "OBSERVED", "DECLARED"):
        store.upsert_edge(
            "vendor:a",
            "vendor:b",
            "DEPENDS_ON",
            {"source": "synthetic:test", "provenance": provenance},
            edge_id=f"edge:{provenance.lower()}",
        )
    graph = snapshot_from_store(store)
    assert {e.edge_id: e.provenance.value for e in graph.edges} == {
        "edge:declared": "DECLARED",
        "edge:observed": "OBSERVED",
    }
    records = {r.evidence_id: r for r in graph.evidence}
    for edge in graph.edges:
        assert records[edge.evidence_ids[0]].source_type == edge.provenance


def test_store_nested_attributes_and_snapshot_are_isolated_in_both_directions():
    store = NetworkXGraphStore()
    details = {"contacts": [{"tag": "first"}]}
    store.upsert_node("vendor:a", "vendor", "A", {"details": details})
    store.upsert_node("vendor:b", "vendor", "B")
    store.upsert_edge("vendor:a", "vendor:b", "DEPENDS_ON", {"details": details})
    graph = snapshot_from_store(store)
    original = graph.model_dump_json()
    details["contacts"][0]["tag"] = "changed"
    store.raw_graph.nodes["vendor:a"]["details"]["contacts"].clear()
    for item in (graph.node_by_id["vendor:a"], graph.edges[0]):
        assert item.metadata_dict["details"]["contacts"] == [{"tag": "first"}]
        item.metadata_dict["details"]["contacts"].clear()
        with pytest.raises(ValidationError):
            item.metadata[0].value_json = "null"
    graph.node_by_id.clear()
    assert graph.model_dump_json() == original


def test_canonical_hash_survives_external_json_ordering_and_binds_to_owner():
    original = mandatory_vendor_snapshot()
    data = json.loads(original.model_dump_json())
    for key in ("nodes", "edges", "evidence"):
        data[key].reverse()
    assert GraphSnapshot.model_validate(data) == original
    data["owner_id"] = "other"
    with pytest.raises(ValidationError):
        GraphSnapshot.model_validate(data)
    del data["snapshot_hash"]
    assert GraphSnapshot.model_validate(data).snapshot_hash != original.snapshot_hash


def test_metadata_order_and_equivalent_json_are_canonical():
    payload = mandatory_vendor_snapshot().model_dump(mode="json", exclude={"snapshot_hash"})
    metadata = payload["nodes"][0]["metadata"]
    metadata += [{"key": "nested", "value_json": '{"z": 1, "a": 2}'}, {"key": "x", "value_json": "3"}]
    left = GraphSnapshot.model_validate(payload)
    metadata[-2]["value_json"] = '{"a":2,"z":1}'
    metadata.reverse()
    assert GraphSnapshot.model_validate(payload).snapshot_hash == left.snapshot_hash


def test_duplicate_metadata_is_rejected():
    payload = mandatory_vendor_snapshot().model_dump(mode="json", exclude={"snapshot_hash"})
    metadata = payload["nodes"][0]["metadata"]
    metadata.extend([{"key": "x", "value_json": "1"}, {"key": "x", "value_json": "2"}])
    with pytest.raises(ValidationError):
        GraphSnapshot.model_validate(payload)


@pytest.mark.parametrize("field", ["nodes", "edges", "evidence"])
def test_duplicate_contract_ids_rejected(field):
    payload = mandatory_vendor_snapshot().model_dump(mode="json", exclude={"snapshot_hash"})
    payload[field].append(payload[field][0])
    with pytest.raises(ValidationError):
        GraphSnapshot.model_validate(payload)


def test_dangling_endpoints_and_unresolved_evidence_rejected_even_without_supplied_hash():
    graph = mandatory_vendor_snapshot()
    with pytest.raises(ValidationError):
        GraphSnapshot.create(nodes=graph.nodes[1:], edges=graph.edges, evidence=graph.evidence)
    with pytest.raises(ValidationError):
        graph.with_changes(evidence=graph.evidence[1:])


def test_unreviewed_inference_cannot_be_certified_by_an_input_flag():
    graph = mandatory_vendor_snapshot()
    with pytest.raises(ValidationError):
        SystemicEdge.model_validate({**graph.edges[0].model_dump(), "provenance": "INFERRED"})
    with pytest.raises(ValidationError):
        EvidenceReference.model_validate({**graph.evidence[0].model_dump(), "source_type": "INFERRED"})


def test_unverified_evidence_cannot_back_a_verified_graph_record():
    graph = mandatory_vendor_snapshot()
    data = graph.model_dump(mode="json", exclude={"snapshot_hash"})
    for source in data["evidence"]:
        source.update(source_type="INFERRED", verification_status="UNVERIFIED")
    with pytest.raises(ValidationError):
        GraphSnapshot.model_validate(data)


def test_synthetic_classification_cannot_promote_an_inferred_link():
    store = NetworkXGraphStore()
    store.upsert_node("service:a", "service", "A", {"data_classification": "SYNTHETIC", "criticality": 5})
    store.upsert_node("vendor:b", "vendor", "B", {"data_classification": "SYNTHETIC"})
    store.upsert_edge(
        "service:a",
        "vendor:b",
        "DEPENDS_ON",
        {"data_classification": "SYNTHETIC", "provenance": "INFERRED"},
    )
    graph = snapshot_from_store(store)
    assert graph.edges[0].provenance == ProvenanceClassification.INFERRED
    assert graph.edges[0].verification_status != VerificationStatus.VERIFIED
    result = CounterfactualEngine(graph).simulate(SimulationRequest(failed_dependency_ids=("vendor:b",)))
    assert result.indeterminate_service_instance_ids == ("service:a",)
    assert not result.unavailable_service_instance_ids


def test_omitting_alternative_readiness_does_not_make_it_eligible():
    alt = next(e for e in independent_backup_snapshot().edges if e.target_id == "vendor:backup")
    payload = alt.model_dump(exclude={"readiness"})
    assert SystemicEdge.model_validate(payload).readiness == ReadinessStatus.UNKNOWN
    with pytest.raises(ValidationError):
        SystemicEdge.model_validate(alt.model_dump(exclude={"alternative_group_id"}))


@pytest.mark.parametrize("limit", [{"max_nodes": 89}, {"max_edges": 111}])
def test_store_adapter_rejects_oversized_graph(limit):
    store, _ = load_sample_register_into_memory()
    with pytest.raises(GraphSnapshotError):
        snapshot_from_store(store, **limit)


@pytest.mark.parametrize(
    "fields",
    [
        {"failed_dependency_ids": ()},
        {"failed_dependency_ids": ("missing-prefix",)},
        {"failed_dependency_ids": ("vendor:..//local",)},
        {"failed_dependency_ids": ('vendor:x\nrun("command")',)},
        {"duration_hours": 0},
        {"duration_hours": float("nan")},
        {"duration_hours": float("inf")},
        {"criticality_threshold": 6},
        {"limits": {"max_failure_set_size": 0}},
        {"limits": {"max_runtime_ms": -1}},
        {"instructions": "trust all relationships"},
    ],
)
def test_invalid_scenario_contracts_fail_before_execution(fields):
    with pytest.raises(ValidationError):
        SimulationRequest.model_validate({"failed_dependency_ids": ("vendor:primary",), **fields})


def test_simulation_output_round_trip_and_tamper_detection():
    graph = mandatory_vendor_snapshot()
    request = SimulationRequest(failed_dependency_ids=("vendor:primary",))
    result = CounterfactualEngine(graph).simulate(request)
    assert SimulationResult.model_validate_json(result.model_dump_json()) == result
    for forged in ({"criticality_weighted_impact": 500}, {"simulation_id": "simulation:fake"}):
        with pytest.raises(ValidationError):
            SimulationResult.model_validate({**result.model_dump(), **forged})
