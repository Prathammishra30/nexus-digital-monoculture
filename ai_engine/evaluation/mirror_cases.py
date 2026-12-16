"""Offline checks and local benchmark. Never run the timing patch in a server."""

import json
from contextlib import nullcontext
from statistics import median
from time import perf_counter
from unittest.mock import patch

from ai_engine.aegis import Gate
from ai_engine.cortex import Offline, Request, investigate
from ai_engine.experiments import FAULTS, execute
from ai_engine.mirror import graph
from backend.services.gateway import Gateway


def evaluate():
    g = Gateway("PUBLIC_DEMO")
    t = g.issue()
    s = g.sessions[t]
    q = Request(question="Shared TSP C outage")
    ordinary = investigate(g, t, q, Offline())
    assert ordinary["mode"] == "OFFLINE_DETERMINISTIC"
    s.investigations[ordinary["investigation_id"]] = ordinary
    registry = {e.evidence_id for e in s.graph.evidence}
    rows = []
    for name in FAULTS:
        data = execute(g, t, s, name)
        s.experiments.clear()
        s.experiments[data["run_id"]] = data
        a, b, c = data["baseline"], data["fault"], data["comparison"]
        assert a["mode"] == "TEST_PROVIDER"
        assert [x["value"] for x in a["claims"]] == [12, 12, 38, 12, 60]
        assert set(a["evidence_ids"]) <= registry
        if name == "mirror_verifier_failure":
            assert b["status"] == "FAILED" and not b["claims"] and c["equal"] is None
            assert any(e.get("verification") == "FAILED" for e in b["events"])
        elif name == "unauthorized_tool":
            assert b["status"] == "REJECTED" and not b["tool_calls"] and not b["claims"]
        else:
            assert c["equal"] and set(b["evidence_ids"]) == set(a["evidence_ids"])
            if name == "mirror_telemetry_failure":
                assert b["telemetry"] == "DEGRADED" and not b["events"]
            else:
                assert c["fallback"] and any(
                    e["outcome"] == "fallback" for e in b["events"]
                )
            if name == "fabricated_claim":
                assert b["rejected"][0]["status"] == "CONTRADICTED"
        rows.append(
            {
                "case": name,
                "baseline_ms": round(a["duration_ms"], 2),
                "fault_ms": round(b["duration_ms"], 2),
                "total_ms": round(data["duration_ms"], 2),
                "equal": c["equal"],
                "fallback": c["fallback"],
                "spans": len(b["events"]),
                "preserved": c["preserved"],
            }
        )
    report = investigate(g, t, Request(question="What if Gemini fails?"), Offline())
    assert report["findings"]["mirror"]["controlled"]
    assert (
        investigate(g, t, Request(question="Recursive NEXUS investigation"), Offline())[
            "status"
        ]
        == "REJECTED"
    )
    return rows


def benchmark():
    g = Gateway("PUBLIC_DEMO")
    token = g.issue()
    s = g.sessions[token]
    start = perf_counter()
    for _ in range(100):
        graph(g, s)
    graph_ms = (perf_counter() - start) * 10
    durations = {True: [], False: []}
    for i in range(12):
        enabled = i % 4 in (0, 3)
        with (
            nullcontext()
            if enabled
            else patch.object(Gate, "span", lambda *a, **kw: nullcontext({}))
        ):
            start = perf_counter()
            r = investigate(
                g, g.issue(), Request(question="Shared TSP C outage"), Offline()
            )
            durations[enabled].append((perf_counter() - start) * 1000)
            assert r["claims"][0]["value"] == 12
    return {
        "graph_ms": graph_ms,
        "with_spans_ms": median(durations[True]),
        "without_spans_ms": median(durations[False]),
    }


if __name__ == "__main__":
    print(
        json.dumps(
            {"controlled": evaluate(), "benchmark": benchmark(), "live": "NOT RUN"}
        )
    )
