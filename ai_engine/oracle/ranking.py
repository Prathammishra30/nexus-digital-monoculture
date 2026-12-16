"""Candidate selection only. Never turn a learned priority into an impact."""

import math
from time import monotonic

from ai_engine.aegis import SIM, verify
from backend.services.gateway import require

from . import registry
from .features import candidates, encode, order

K = 4


def rank(gate, *, research=False, unavailable=False, timeout=2.0):
    with gate.session.lock, gate.span("oracle", operation="candidate_ranking") as event:
        gate.check()
        require("oracle:rank" in gate.session.permissions, 403)
        gate.call("oracle", "graph")
        graph = gate.session.graph
        try:
            _, pairs = candidates(graph)
        except ValueError:
            require(False, 422)
        ranking = list(range(len(pairs)))
        mode = "EXACT_ENUMERATION"
        version = None
        if len(pairs) > K:
            with gate.span("oracle", operation="feature_extraction"):
                f = encode(graph)
            mode = "HEURISTIC_RANKING"
            scores = f["scores"]["pruning"]
            if research or unavailable:
                require(gate.dataset in gate.gateway.samples, 403)
                try:
                    until = monotonic() + timeout
                    with gate.span("oracle", operation="model_loading"):
                        if unavailable:
                            raise FileNotFoundError
                        require(gate.gateway.mode == "LOCAL_DEMO", 403)
                        model = registry.load()
                    with gate.span("oracle", operation="neural_inference"):
                        if monotonic() > until:
                            raise TimeoutError
                        neural = registry.predict(model, f)
                        if monotonic() > until:
                            raise TimeoutError
                        if len(neural) != len(pairs) or not all(
                            math.isfinite(v) for v in neural
                        ):
                            raise ValueError("invalid priorities")
                        version = registry.card()["selected"]
                        scores = neural
                        mode = "ORACLE_NEURAL"
                except (
                    ImportError,
                    OSError,
                    RuntimeError,
                    ValueError,
                    KeyError,
                    StopIteration,
                ) as exc:
                    with gate.span(
                        "oracle", operation="fallback", reason=type(exc).__name__
                    ):
                        mode = "ORACLE_FALLBACK"
            ranking = order(pairs, scores)
        gate.check()
        event.update(strategy=mode, model_version=version)
        return {
            "strategy": mode,
            "model_version": version,
            "snapshot_hash": gate.snapshot,
            "universe": len(pairs),
            "simulation_budget": K,
            "selected": [pairs[i] for i in ranking[:K]],
        }


def search(gate, **options):
    plan = rank(gate, **options)
    results = []
    claims = []
    for pair in plan["selected"]:
        exact = gate.call("risk", SIM, failed_dependency_ids=pair)
        with gate.span("validator", operation="pair_verification"):
            checked = verify(gate, exact, pair)
        claims.extend(checked)
        values = {c.metric: c.value for c in checked}
        results.append(
            {
                "pair": pair,
                "simulation_id": exact.simulation_id,
                "impact": values["criticality_weighted_impact"],
                "indeterminate": values["indeterminate_service_instance_ids"],
                "metrics": values,
            }
        )
    best = max(results, key=lambda r: r["impact"], default=None)
    return dict(
        **plan,
        evaluated=len(results),
        unexplored=plan["universe"] - len(results),
        complete=len(results) == plan["universe"],
        results=results,
        best=best,
    ), claims


def controlled(gateway, token, start):
    from time import perf_counter
    from uuid import uuid4

    from ai_engine.aegis import Budget, Gate

    def run(unavailable):
        gate = Gate(gateway, token, gateway.sessions[token], Budget(seconds=3))
        result, claims = search(gate, unavailable=unavailable)
        return {
            "investigation_id": gate.id,
            "events": gate.events,
            "telemetry": gate.telemetry,
            "mode": gate.mode,
            "findings": {"oracle": result},
            "claims": [c.model_dump() for c in claims],
        }

    normal = run(False)
    fault = run(True)

    def values(run):
        return [(c["subject"], c["metric"], c["value"]) for c in run["claims"]]

    comparison = {
        "baseline": values(normal),
        "fault": values(fault),
        "equal": values(normal) == values(fault),
        "fallback": fault["findings"]["oracle"]["strategy"] == "ORACLE_FALLBACK",
    }
    return {
        "run_id": uuid4().hex,
        "classification": "CONTROLLED_EXPERIMENT",
        "experiment_id": "mirror_oracle_unavailable",
        "baseline": normal,
        "fault": fault,
        "comparison": comparison,
        "duration_ms": (perf_counter() - start) * 1000,
        "assumptions": "SYNTHETIC. Default pruning versus injected missing artifact. Neither leg runs neural inference.",
    }
