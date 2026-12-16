"""Measure wall time for seven local Phase 2 operations on fixed synthetic inputs."""

from __future__ import annotations

import argparse
import json
import os
import platform
from collections.abc import Callable
from importlib.metadata import version
from statistics import median
from time import perf_counter_ns

from discovery_engine.institution_register import (
    SAMPLE_REGISTER_PATH,
    load_institution_vendor_register,
    load_register_into_graph,
    load_sample_register_into_memory,
)
from graph import NetworkXGraphStore, snapshot_from_store
from nexus_domain import (
    GraphSnapshot,
    InstitutionVendorRegister,
    MitigationIntervention,
    MitigationKind,
    MitigationRequest,
    ReadinessStatus,
    SimulationRequest,
)
from risk_engine.counterfactual import CounterfactualEngine
from scripts.counterfactual_demo import backup_plan
from tests.systemic_fixtures import correlated_backup_snapshot, independent_backup_snapshot


def sample() -> GraphSnapshot:
    store, _ = load_sample_register_into_memory()
    return snapshot_from_store(store)


def expanded() -> GraphSnapshot:
    """Replicate each bank ten times with distinct IDs, retaining shared suppliers."""
    template = load_institution_vendor_register(SAMPLE_REGISTER_PATH)
    records = [
        {**record.model_dump(), "institution": f"{record.institution} cohort {cohort}"}
        for cohort in range(10)
        for record in template.records
    ]
    store = NetworkXGraphStore()
    load_register_into_graph(InstitutionVendorRegister(records=records), store, trusted_fixture=True)
    return snapshot_from_store(store)


def disable_backup(graph: GraphSnapshot, scenario: SimulationRequest) -> MitigationRequest:
    backup = next(item for item in graph.edges if item.target_id == "vendor:backup")
    return MitigationRequest(
        interventions=(
            MitigationIntervention(
                kind=MitigationKind.CHANGE_BACKUP_READINESS,
                edge_id=backup.edge_id,
                readiness=ReadinessStatus.NOT_READY,
                note="SYNTHETIC readiness sensitivity test",
            ),
        ),
        scenario_requests=(scenario,),
    )


def median_ms(operation: Callable, repeat: int) -> float:
    operation()  # Warm up separately per operation.
    timings = []
    for _ in range(repeat):
        start = perf_counter_ns()
        operation()
        timings.append(perf_counter_ns() - start)
    return round(median(timings) / 1_000_000, 4)


def benchmark(build: Callable[[], GraphSnapshot], repeat: int, *, register: bool) -> dict:
    def construct() -> CounterfactualEngine:
        return CounterfactualEngine(build())

    engine = construct()
    graph = engine.snapshot
    target, second = (
        ("vendor:shared-tsp-c", "vendor:cbs-provider-a")
        if register
        else ("vendor:primary", "vendor:backup")
    )
    single = SimulationRequest(failed_dependency_ids=(target,))
    multiple = SimulationRequest(failed_dependency_ids=(target, second))
    service = min(item.source_id for item in graph.edges if item.target_id == target)
    plan = (
        backup_plan((service,), "vendor:upi-switch-provider-b", single)
        if register
        else disable_backup(graph, single)
    )

    def search() -> None:
        if not engine.minimal_failure_sets(service).search_completed:
            raise RuntimeError("Benchmark failure-set search exhausted its budget")

    operations = {
        "construction": construct,
        "single": lambda: engine.simulate(single),
        "multiple": lambda: engine.simulate(multiple),
        "spof": lambda: engine.find_single_points_of_failure(minimum_institutions=1),
        "common_mode": engine.find_common_mode_failures,
        "minimal_sets": search,
        "mitigation": lambda: engine.compare_mitigation(plan),
    }
    return {
        "nodes": len(graph.nodes),
        "edges": len(graph.edges),
        "snapshot_hash": graph.snapshot_hash,
        "single_target": target,
        "multi_targets": multiple.failed_dependency_ids,
        "target_service": service,
        "intervention": plan.interventions[0].kind.value,
        "median_ms": {name: median_ms(run, repeat) for name, run in operations.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", default=5, type=int, choices=range(1, 31), metavar="1..30")
    repeat = parser.parse_args().repeat
    cases = {
        "bank_register": benchmark(sample, repeat, register=True),
        "expanded_register": benchmark(expanded, repeat, register=True),
        "shared_upstream": benchmark(correlated_backup_snapshot, repeat, register=False),
        "alternative_group": benchmark(independent_backup_snapshot, repeat, register=False),
    }
    report = {
        "data_classification": "SYNTHETIC",
        "runtime": {
            "python": platform.python_version(),
            "networkx": version("networkx"),
            "pydantic": version("pydantic"),
            "os": f"{platform.system()} {platform.release()}",
            "processor": platform.processor() or platform.machine(),
            "logical_cpus": os.cpu_count(),
        },
        "repetitions": repeat,
        "method": (
            "Median elapsed ms via perf_counter_ns, one warmup per operation. Single process. "
            "Construction includes loading or generation, snapshot and engine initialization. "
            "Other operations reuse the engine. Mitigation changes one service. Small synthetic "
            "measurements provide no evidence of production capacity."
        ),
        "cases": cases,
    }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
