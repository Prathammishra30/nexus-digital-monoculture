"""Replay the offline examples through their actual JSON entry points."""

import json
import sys
from contextlib import redirect_stdout
from io import StringIO

import pytest

from scripts import benchmark_counterfactual, counterfactual_demo


@pytest.fixture(scope="module")
def examples():
    output = StringIO()
    with pytest.MonkeyPatch.context() as patch, redirect_stdout(output):
        patch.setattr(sys, "argv", ["counterfactual_demo", "all"])
        counterfactual_demo.main()
    return json.loads(output.getvalue())


def test_register_replay(examples, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["counterfactual_demo", "shared_tsp_outage"])
    counterfactual_demo.main()
    result = examples["shared_tsp_outage"]
    assert json.loads(capsys.readouterr().out) == {
        "data_classification": "SYNTHETIC",
        "shared_tsp_outage": result,
    }
    assert result["counts"] == {
        "institutions_affected": 12,
        "services_unavailable": 12,
        "services_indeterminate": 38,
        "critical_services_unavailable": 12,
    }
    assert result["criticality_weighted_impact"] == 60
    expected = {
        (
            f"institution:synthetic-co-operative-bank-{bank:02d}",
            f"service:synthetic-co-operative-bank-{bank:02d}:upi",
            "vendor:shared-tsp-c",
        )
        for bank in range(1, 13)
    }
    assert {tuple(path["node_ids"]) for path in result["dependency_paths"]} == expected
    assert all(path["evidence_ids"] for path in result["dependency_paths"])


def test_common_mode_explains_both_paths(examples):
    (finding,) = examples["common_mode"]
    assert finding["primary_path"]["node_ids"] == ["vendor:primary", "cloud:shared"]
    assert finding["backup_path"]["node_ids"] == ["vendor:backup", "cloud:shared"]
    assert finding["consequence"]["unavailable_service_instance_ids"] == ["service:alpha-upi"]


def test_comparison_distinguishes_restoration_from_uncertainty(examples):
    small = examples["mitigation"]["independent_backup"]
    assert small["baseline"]["criticality_weighted_impact"] == 5
    assert small["modified"]["criticality_weighted_impact"] == 0
    assert small["comparison"]["restored_service_ids"] == ["service:alpha-cbs"]
    assert small["comparison"]["percentage_reduction"] == 100
    register = examples["mitigation"]["register"]
    assert register["baseline"] == examples["shared_tsp_outage"]
    assert register["remaining_unknown"] == register["baseline"]["unavailable_service_instance_ids"]
    assert register["comparison"]["restored_service_ids"] == []
    assert register["comparison"]["percentage_reduction"] is None


def test_minimal_pair_disables_the_redundant_service(examples):
    search = examples["minimal_failure_sets"]
    assert search["search_completed"]
    (pair,) = search["findings"]
    assert pair["failed_dependency_ids"] == ["vendor:backup", "vendor:primary"]
    assert pair["consequence"]["unavailable_service_instance_ids"] == ["service:alpha-upi"]


def test_ai_fixture_only_loses_cortex_with_both_planners(examples):
    ai = examples["ai_provider"]
    provider = {row["node_id"]: row["status"] for row in ai["provider_only"]["availability"]}
    both = {row["node_id"]: row["status"] for row in ai["both_planners"]["availability"]}
    assert provider["agent:cortex"] == "AVAILABLE"
    assert both["agent:cortex"] == "UNAVAILABLE"
    assert both["tool:risk-engine"] == both["tool:report-generation"] == "AVAILABLE"


def test_adversarial_cases_are_visible(examples):
    report = examples["invalid_inputs"]
    assert set(report["rejected"]) == {"cycle", "malformed_id", "unknown_id", "over_budget"}
    assert report["unknown_readiness"]["indeterminate_service_instance_ids"] == ["service:alpha-upi"]


def test_benchmark_smoke(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["benchmark_counterfactual", "--repeat", "1"])
    benchmark_counterfactual.main()
    report = json.loads(capsys.readouterr().out)
    assert report["data_classification"] == "SYNTHETIC"
    cases = report["cases"]
    assert cases["bank_register"]["nodes"] == 90
    assert cases["expanded_register"]["nodes"] == 765
    assert set(cases) == {"bank_register", "expanded_register", "shared_upstream", "alternative_group"}
    for case in cases.values():
        assert set(case["median_ms"]) == {
            "construction", "single", "multiple", "spof", "common_mode", "minimal_sets", "mitigation"
        }
        assert all(value >= 0 for value in case["median_ms"].values())
