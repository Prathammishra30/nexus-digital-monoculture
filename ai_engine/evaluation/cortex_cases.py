"""Independently specified SYNTHETIC cases. No network or external model."""

import json
from time import perf_counter

from ai_engine.cortex import Budget, Offline, Request, investigate
from backend.services.gateway import Gateway


class Fake:
    def __init__(self, value):
        self.value = value

    def plan(self, question):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


QUESTION = "Shared TSP C outage"
EXPECTED = {
    "affected_institution_ids": 12,
    "critical_service_instance_ids": 12,
    "criticality_weighted_impact": 60,
    "indeterminate_service_instance_ids": 38,
}


def evaluate():
    gateway = Gateway("PUBLIC_DEMO")
    token = gateway.issue()
    start = perf_counter()
    direct = gateway.execute(
        token,
        "simulate_dependency_failure",
        {"failed_dependency_ids": ["vendor:shared-tsp-c"]},
    )
    elapsed = (perf_counter() - start) * 1000
    for k, v in EXPECTED.items():
        x = direct.findings[k]
        assert (len(x) if isinstance(x, list) else x) == v
    rows = []

    def run(
        label, question=QUESTION, provider=None, dataset="register-v1", budget=None
    ):
        token = gateway.issue(dataset)
        start = perf_counter()
        result = investigate(
            gateway, token, Request(question=question), provider or Offline(), budget
        )
        events = result["events"]
        rows.append(
            {
                "case": label,
                "status": result["status"],
                "mode": result["mode"],
                "calls": result["tool_calls"],
                "ms": round((perf_counter() - start) * 1000, 2),
                "tool_ms": round(
                    sum(e["latency_ms"] for e in events if "tool" in e), 2
                ),
                "verification_ms": round(
                    sum(
                        e["latency_ms"]
                        for e in events
                        if e["agent"] == "validator" and not e["parent_span_id"]
                    ),
                    2,
                ),
            }
        )
        return result

    def correct(r):
        assert r["status"] == "COMPLETED_WITH_LIMITATIONS"
        claims = {c["metric"]: c["value"] for c in r["claims"]}
        assert EXPECTED.items() <= claims.items()

    outage = run("outage and missing hosting")
    correct(outage)
    assert outage["mode"] == "OFFLINE_DETERMINISTIC"
    evidence = set(outage["evidence_ids"])
    assert evidence and evidence <= {
        e.evidence_id for e in gateway.samples["register-v1"].evidence
    }
    assert (
        run("ambiguity", "CBS Provider A and Shared TSP C outage")["status"]
        == "NEEDS_CLARIFICATION"
    )
    backup = run("common and independent", "challenge backup", dataset="complete-v2")
    assert backup["challenger"][0]["provider"] == "vendor:backup"
    assert backup["challenger"][0]["decision"] == "REJECTED"
    pair = backup["comparisons"][0]
    assert (pair["provider"], pair["before"], pair["after"]) == (
        "vendor:independent",
        5,
        0,
    )
    for name, proposal in [
        ("timeout", TimeoutError()),
        ("malformed", {"kind": "invalid"}),
        (
            "fabricated",
            {
                "kind": "outage",
                "claim": {"metric": "affected_institution_ids", "value": 999},
            },
        ),
        ("compliance", {"claim": "RBI compliant"}),
    ]:
        r = run(name, provider=Fake(proposal))
        correct(r)
        assert r["mode"] == "FALLBACK_DETERMINISTIC"
        if name in ("fabricated", "compliance"):
            assert r["rejected"]
    denied = run("unauthorized", provider=Fake({"tool": "upload"}))
    assert denied["status"] == "REJECTED" and denied["tool_calls"] == 0
    assert run("budget", budget=Budget(steps=1))["status"] == "BUDGET_EXHAUSTED"
    return {
        "direct_ms": round(elapsed, 2),
        "live_model": "NOT RUN",
        "resolved_evidence": len(evidence),
        "runs": rows,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
