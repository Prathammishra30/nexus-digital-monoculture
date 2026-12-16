"""Run the six offline Phase 2 examples from the checkout with python -m scripts.counterfactual_demo."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from discovery_engine.institution_register import SAMPLE_REGISTER_PATH, load_sample_register_into_memory
from graph import snapshot_from_store
from nexus_domain import (
    ComputationLimit,
    InstitutionVendorScenario,
    MitigationIntervention,
    MitigationKind,
    MitigationRequest,
    ReadinessStatus,
    SimulationRequest,
    SimulationResult,
    SystemicNodeKind,
)
from risk_engine.counterfactual import CounterfactualEngine, CounterfactualError
from tests.systemic_fixtures import (
    ai_provider_snapshot,
    correlated_backup_snapshot,
    cyclic_snapshot,
    independent_backup_snapshot,
    mandatory_vendor_snapshot,
    node,
    snapshot,
    unknown_readiness_snapshot,
)

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "config/scenarios/shared_tsp_outage.json"


def banking_case() -> tuple[CounterfactualEngine, SimulationRequest]:
    scenario = InstitutionVendorScenario.model_validate_json(SCENARIO.read_bytes())
    # The scenario selects a target. Its reference paths are never used as simulation output.
    if (ROOT / scenario.source_dataset).resolve() != SAMPLE_REGISTER_PATH:
        raise ValueError("The demo only accepts the bundled synthetic register")
    store, _ = load_sample_register_into_memory()
    graph = snapshot_from_store(store)
    if not all(item.synthetic for item in graph.nodes):
        raise ValueError("Demo requires a wholly synthetic snapshot")
    return CounterfactualEngine(graph), SimulationRequest(failed_dependency_ids=(scenario.target_node_id,))


def outcome(result: SimulationResult) -> dict:
    """Keep paths and their evidence. Avoid printing every unaffected node and evidence ID."""
    data = result.model_dump(mode="json", exclude={"availability": True, "snapshot": {"evidence_ids"}})
    data["counts"] = {
        "institutions_affected": len(result.affected_institution_ids),
        "services_unavailable": len(result.unavailable_service_instance_ids),
        "services_indeterminate": len(result.indeterminate_service_instance_ids),
        "critical_services_unavailable": len(result.critical_service_instance_ids),
    }
    return data


def shared_tsp_outage() -> dict:
    engine, request = banking_case()
    return outcome(engine.simulate(request))


def common_mode() -> list[dict]:
    findings = CounterfactualEngine(correlated_backup_snapshot()).find_common_mode_failures()
    return [
        {
            **finding.model_dump(mode="json", exclude={"consequence"}),
            "consequence": outcome(finding.consequence),
        }
        for finding in findings
    ]


def backup_plan(services: tuple[str, ...], backup: str, scenario: SimulationRequest) -> MitigationRequest:
    return MitigationRequest(
        interventions=tuple(
            MitigationIntervention(
                kind=MitigationKind.ADD_ELIGIBLE_BACKUP,
                service_instance_id=service,
                provider_id=backup,
                readiness=ReadinessStatus.READY,
                note="SYNTHETIC hypothetical ready backup for this scenario",
            )
            for service in services
        ),
        scenario_requests=(scenario,),
    )


def compare_backup(engine: CounterfactualEngine, scenario: SimulationRequest, backup: str) -> dict:
    services = engine.simulate(scenario).unavailable_service_instance_ids
    result = engine.compare_mitigation(backup_plan(services, backup, scenario))
    comparison = result.comparisons[0]
    return {
        "hypothetical_backup": backup,
        "readiness": ReadinessStatus.READY.value,
        "baseline": outcome(comparison.baseline),
        "modified": outcome(comparison.modified),
        "remaining_unknown": sorted(set(services) & set(comparison.modified.indeterminate_service_instance_ids)),
        "comparison": comparison.model_dump(mode="json", exclude={"baseline", "modified"}),
        "shared_upstream_warnings": result.shared_upstream_warnings,
        "evidence_ids": result.evidence_ids,
        "limitations": result.limitations,
    }


def mitigation() -> dict:
    primary = mandatory_vendor_snapshot()
    fixture = snapshot((*primary.nodes, node("vendor:backup", SystemicNodeKind.VENDOR)), primary.edges)
    engine, scenario = banking_case()
    return {
        "independent_backup": compare_backup(
            CounterfactualEngine(fixture),
            SimulationRequest(failed_dependency_ids=("vendor:primary",)),
            "vendor:backup",
        ),
        "register": compare_backup(engine, scenario, "vendor:upi-switch-provider-b"),
        "interpretation": (
            "Weighted impact counts confirmed unavailability only. A transition to indeterminate "
            "does not establish restoration. Reported hosting details in the register are unverified."
        ),
    }


def minimal_failure_sets() -> dict:
    engine = CounterfactualEngine(independent_backup_snapshot())
    search = engine.minimal_failure_sets("service:alpha-upi")
    return search.model_dump(mode="json")


def ai_provider() -> dict:
    engine = CounterfactualEngine(ai_provider_snapshot())
    return {
        "scope": "Synthetic dependencies only. No live provider, runtime fallback or telemetry.",
        "provider_only": engine.simulate(
            SimulationRequest(failed_dependency_ids=("ai_provider:external-llm",))
        ).model_dump(mode="json"),
        "both_planners": engine.simulate(
            SimulationRequest(failed_dependency_ids=("ai_provider:external-llm", "tool:offline-deterministic"))
        ).model_dump(mode="json"),
    }


def invalid_inputs() -> dict:
    engine = CounterfactualEngine(unknown_readiness_snapshot())
    rejected = {}
    cases = {
        "malformed_id": lambda: SimulationRequest(failed_dependency_ids=("../../invalid",)),
        "unknown_id": lambda: engine.simulate(SimulationRequest(failed_dependency_ids=("vendor:absent",))),
        "cycle": lambda: CounterfactualEngine(cyclic_snapshot()),
        "over_budget": lambda: engine.simulate(
            SimulationRequest(
                failed_dependency_ids=("vendor:primary", "vendor:backup"),
                limits=ComputationLimit(max_failed_dependencies=1),
            )
        ),
    }
    for case, operation in cases.items():
        try:
            operation()
        except ValidationError as error:
            rejected[case] = error.errors(include_input=False)[0]["msg"]
        except CounterfactualError as error:
            rejected[case] = str(error)
        else:
            raise RuntimeError(f"Unexpected acceptance of {case}")
    return {
        "rejected": rejected,
        "unknown_readiness": outcome(engine.simulate(SimulationRequest(failed_dependency_ids=("vendor:primary",)))),
    }


def main() -> None:
    examples = {
        "shared_tsp_outage": shared_tsp_outage,
        "common_mode": common_mode,
        "mitigation": mitigation,
        "minimal_failure_sets": minimal_failure_sets,
        "ai_provider": ai_provider,
        "invalid_inputs": invalid_inputs,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="?", default="all", choices=(*examples, "all"))
    selection = parser.parse_args().scenario
    results = {name: run() for name, run in examples.items() if selection in (name, "all")}
    print(json.dumps({"data_classification": "SYNTHETIC", **results}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
