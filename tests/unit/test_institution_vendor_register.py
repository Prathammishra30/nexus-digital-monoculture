"""Tests for deterministic Institution Vendor Register ingestion."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from discovery_engine.institution_register import (
    SAMPLE_REGISTER_PATH,
    InstitutionVendorRegisterFormatError,
    load_institution_vendor_register,
    load_register_into_graph,
    load_sample_register_into_memory,
)
from graph import create_graph_store
from nexus_domain import (
    BankingService,
    DataClassification,
    InstitutionVendorRegisterRecord,
    InstitutionVendorScenario,
    node_ids_for_record,
)

ROOT = Path(__file__).resolve().parents[2]
SCENARIO_PATH = ROOT / "config" / "scenarios" / "shared_tsp_outage.json"
REGULATORY_MAP_PATH = ROOT / "config" / "regulatory_map.json"


def test_register_record_normalizes_service_and_uses_stable_typed_ids():
    record = InstitutionVendorRegisterRecord(
        institution="  SYNTHETIC Co-operative Bank 01 ",
        service="upi",
        vendor="Shared TSP C",
        vendor_category="Technical Service Provider",
        criticality=5,
        hosting_region="SYNTHETIC-REGION-WEST",
        sub_vendor="Cloud Hosting J",
        data_classification="synthetic",
    )

    node_ids = node_ids_for_record(record)
    assert record.service is BankingService.UPI
    assert record.data_classification is DataClassification.SYNTHETIC
    assert node_ids.institution_id == "institution:synthetic-co-operative-bank-01"
    assert node_ids.service_id == "service:synthetic-co-operative-bank-01:upi"
    assert node_ids.vendor_id == "vendor:shared-tsp-c"
    assert node_ids.sub_vendor_id == "sub_vendor:cloud-hosting-j"
    assert node_ids.hosting_region_id == "region:synthetic-region-west"


def test_register_rejects_invalid_criticality():
    with pytest.raises(ValidationError):
        InstitutionVendorRegisterRecord(
            institution="Example Bank",
            service="CBS",
            vendor="Example Vendor",
            vendor_category="Core Banking",
            criticality=6,
        )


def test_csv_and_json_registers_are_loaded_and_validated(tmp_path: Path):
    csv_register = load_institution_vendor_register(SAMPLE_REGISTER_PATH)
    assert len(csv_register.records) == 50
    assert len({record.institution for record in csv_register.records}) == 25
    assert all(record.data_classification is DataClassification.SYNTHETIC for record in csv_register.records)

    json_path = tmp_path / "register.json"
    json_path.write_text(
        json.dumps(
            {
                "records": [
                    {
                        "institution": "JSON Co-operative Bank",
                        "service": "Mobile Banking",
                        "vendor": "Mobile Banking Platform E",
                        "vendor_category": "Digital Banking",
                        "criticality": 4,
                        "hosting_region": "SYNTHETIC-REGION-WEST",
                        "data_classification": "SYNTHETIC",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    json_register = load_institution_vendor_register(json_path)
    assert json_register.source_name == "register.json"
    assert json_register.records[0].service is BankingService.MOBILE_BANKING

    bad_csv_path = tmp_path / "missing_required_column.csv"
    bad_csv_path.write_text("institution,service\nExample Bank,UPI\n", encoding="utf-8")
    with pytest.raises(InstitutionVendorRegisterFormatError, match="vendor"):
        load_institution_vendor_register(bad_csv_path)


def test_synthetic_sample_loads_to_default_networkx_graph_with_exact_counts():
    store, summary = load_sample_register_into_memory()

    assert summary.model_dump() == {
        "records_loaded": 50,
        "institution_count": 25,
        "service_count": 50,
        "vendor_count": 12,
        "hosting_region_count": 3,
        "node_count": 90,
        "edge_count": 112,
    }
    assert store.stats() == {"nodes": 90, "edges": 112}
    synthetic_party_nodes = [
        node
        for node in store.list_nodes()
        if node["node_type"] in {"institution", "vendor"}
    ]
    assert len(synthetic_party_nodes) == 37
    assert {node["data_classification"] for node in synthetic_party_nodes} == {"SYNTHETIC"}

    register = load_institution_vendor_register(SAMPLE_REGISTER_PATH)
    repeated_summary = load_register_into_graph(register, store)
    assert repeated_summary.node_count == 90
    assert repeated_summary.edge_count == 112


def test_register_loader_preserves_existing_software_supply_chain_nodes():
    store = create_graph_store()
    store.upsert_node("repo:legacy-supply-chain", "application", "Legacy Supply Chain Repository")

    summary = load_register_into_graph(load_institution_vendor_register(SAMPLE_REGISTER_PATH), store)

    assert store.get_node("repo:legacy-supply-chain") is not None
    assert summary.node_count == 91
    assert summary.edge_count == 112


def test_synthetic_label_alone_does_not_verify_untrusted_register():
    store = create_graph_store()
    load_register_into_graph(load_institution_vendor_register(SAMPLE_REGISTER_PATH), store)
    assert store.get_node("vendor:shared-tsp-c")["verification_status"] == "UNVERIFIED"
    assert all(edge["verification_status"] == "UNVERIFIED" for edge in store.list_edges())


def test_shared_tsp_scenario_references_actual_synthetic_graph_paths():
    store, _ = load_sample_register_into_memory()
    scenario = InstitutionVendorScenario.model_validate(json.loads(SCENARIO_PATH.read_text(encoding="utf-8")))

    assert scenario.target_node_id == "vendor:shared-tsp-c"
    assert store.get_node(scenario.target_node_id) is not None
    assert all(store.get_node(path.institution_node_id) is not None for path in scenario.reference_paths)
    assert all(store.get_node(path.service_node_id) is not None for path in scenario.reference_paths)
    assert all(
        scenario.target_node_id
        in {node["id"] for node in store.get_neighbors(path.service_node_id, "out", "DEPENDS_ON")}
        for path in scenario.reference_paths
    )

    upstream_institutions = {
        node["id"]
        for node in store.reverse_reachable(scenario.target_node_id)
        if node["node_type"] == "institution"
    }
    assert len(upstream_institutions) == 12
    assert upstream_institutions == {path.institution_node_id for path in scenario.reference_paths}


def test_regulatory_map_has_verified_source_and_explicit_non_compliance_scope():
    regulatory_map = json.loads(REGULATORY_MAP_PATH.read_text(encoding="utf-8"))

    assert regulatory_map["source_document"]["document_id"] == "RBI/DoS/2026-27/437"
    assert regulatory_map["source_document"]["verification_status"] == "verified_against_rbi_org_in"
    assert regulatory_map["source_document"]["evidence_id"] == "regulatory:rbi-dos-2026-27-437"
    assert regulatory_map["source_document"]["official_url"].startswith("https://www.rbi.org.in/")
    assert {clause["clause"] for clause in regulatory_map["clauses"]} == {"72(3)", "79", "131"}
    assert all(clause["reference"].startswith("RBI/DoS/2026-27/437") for clause in regulatory_map["clauses"])
    assert all(clause["official_url"] == regulatory_map["source_document"]["official_url"] for clause in regulatory_map["clauses"])
    assert all(clause["evidence_id"].startswith("regulatory:rbi-dos-2026-27-437:") for clause in regulatory_map["clauses"])
    assert all(clause["verification_date"] == "2026-12-15" for clause in regulatory_map["clauses"])
    assert "not a fully validated end-to-end data-flow map" in regulatory_map["product_scope_disclaimer"]
