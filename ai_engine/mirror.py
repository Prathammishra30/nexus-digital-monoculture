"""Session-local architecture projections. No execution or provider probes."""

from collections import Counter

import networkx as nx

from backend.services.gateway import require

from .aegis import verify_mirror
from .providers.investigation import Gemini, configured

CONFIG = "CONFIGURATION_ANALYSIS"
LIVE = "LIVE_OBSERVATION"
CONTROL = "CONTROLLED_EXPERIMENT"
REQUIRED = {
    "oracle": ["registry", "structural_encoder"],
    "torch_ranker": ["safetensors_artifact", "pytorch"],
    "planning": ["supervisor"],
    "language": ["supervisor"],
    "retrieval": ["discovery"],
    "simulation": ["risk", "engine", "discovery"],
    "mitigation": ["worker:mitigation", "challenger", "engine", "risk", "discovery"],
    "regulatory": ["worker:regulatory"],
    "verification": ["validator", "evidence"],
    "report": ["renderer", "validator", "engine", "risk", "discovery", "evidence"],
    "tracing": ["collector"],
    "supervisor": ["langgraph"],
    "registry": ["gateway", "aegis"],
    "gateway": ["storage"],
    "evidence": ["storage"],
    **{
        w: ["supervisor", "registry"]
        for w in (
            "discovery",
            "risk",
            "worker:mitigation",
            "challenger",
            "worker:regulatory",
            "validator",
        )
    },
}


def graph(gateway, session):
    graph = nx.MultiDiGraph()

    def link(a, b, kind, source="ai_engine/mirror.py", label=CONFIG):
        graph.add_edge(
            a,
            b,
            relation=kind,
            source=source,
            classification=label,
            evidence_id=f"{source}:{a}:{kind}:{b}",
        )

    for name, deps in REQUIRED.items():
        for dep in deps:
            link(name, dep, "REQUIRES")
    for p in ["offline", "gemini"]:
        link("planning", p, "ALTERNATIVE")
    link("oracle", "deterministic_pruning", "ALTERNATIVE")
    link("oracle", "torch_ranker", "EXPERIMENTAL")
    link("oracle", "engine", "INVOKES")
    link("language", "gemini", "REQUIRES")
    link("collector", "supervisor", "OBSERVES")
    link("aegis", "engine", "VERIFIES")
    link("risk", "engine", "INVOKES")
    link("storage", "evidence", "STORES")
    link(
        "supervisor",
        "gemini" if isinstance(configured(gateway.mode), Gemini) else "offline",
        "CONFIGURED_PROVIDER",
        "server-config",
    )
    for run in session.investigations.values():
        for event in run["events"]:
            ref = event["trace_id"] + "/" + event["span_id"]
            if event.get("provider") == "Gemini":
                link("supervisor", "gemini", "OBSERVED_PROVIDER", ref, LIVE)
            operation = event.get("operation")
            if operation == "feature_extraction":
                link("oracle", "structural_encoder", "INVOKES", ref, LIVE)
            if operation == "candidate_ranking" and event.get("strategy") in (
                "ORACLE_FALLBACK",
                "HEURISTIC_RANKING",
            ):
                link("oracle", "deterministic_pruning", "INVOKES", ref, LIVE)
            worker = event["agent"]
            if worker in CAPS:
                worker = "worker:" + worker
            if (
                event.get("authorized")
                and worker in REQUIRED
                and event.get("tool") != "mirror_read"
            ):
                link(worker, "registry", "INVOKES", ref, LIVE)
            if event.get("provider") == "Offline":
                link("supervisor", "offline", "OBSERVED_PROVIDER", ref, LIVE)
    return graph


def topology(g):
    return {
        "nodes": [
            {
                "id": i,
                "type": "capability" if i in CAPS else "component",
                "status": "OBSERVED"
                if any(
                    d["classification"] == LIVE
                    for _, _, d in list(g.in_edges(i, data=True))
                    + list(g.out_edges(i, data=True))
                )
                else "DECLARED",
                "upstream": "UNKNOWN" if i == "gemini" else None,
            }
            for i in sorted(g)
        ],
        "edges": [
            dict(source_id=a, target_id=b, **d) for a, b, d in g.edges(data=True)
        ],
    }


CAPS = (
    "planning",
    "language",
    "retrieval",
    "simulation",
    "mitigation",
    "regulatory",
    "verification",
    "report",
    "tracing",
)


def capabilities(g, failed=(), external=None):
    def status(node):
        if node in failed:
            return "UNAVAILABLE"
        if node == "gemini":
            return external or "INDETERMINATE"
        deps = [
            status(b)
            for _, b, d in g.out_edges(node, data=True)
            if d["relation"] == "REQUIRES"
        ]
        for state in ("UNAVAILABLE", "INDETERMINATE", "DEGRADED"):
            if state in deps:
                return state
        choices = [
            status(b)
            for _, b, d in g.out_edges(node, data=True)
            if d["relation"] == "ALTERNATIVE"
        ]
        if choices and "AVAILABLE" not in choices:
            return "INDETERMINATE" if "INDETERMINATE" in choices else "UNAVAILABLE"
        return "AVAILABLE"

    return {c: status(c) for c in CAPS}


def providers(gateway, session):
    events = sorted(
        [
            e
            for r in session.investigations.values()
            for e in r["events"]
            if e.get("provider") == "Gemini"
        ],
        key=lambda e: e["ended"],
    )
    ok = [e for e in events if e["outcome"] == "ok"]
    bad = [e for e in events if e["outcome"] != "ok"]
    state = (
        "CONFIGURED_UNTESTED"
        if isinstance(configured(gateway.mode), Gemini)
        else "NOT_CONFIGURED"
    )
    if events:
        state = (
            "HEALTHY_OBSERVED" if events[-1]["outcome"] == "ok" else "DEGRADED_OBSERVED"
        )
    return {
        "provider": "gemini",
        "status": state,
        "classification": LIVE if events else CONFIG,
        "requests": len(events),
        "last_success": ok[-1]["ended"] if ok else None,
        "last_failure": bad[-1]["ended"] if bad else None,
        "last_error": bad[-1].get("error") if bad else None,
        "fallbacks": sum(e["outcome"] == "fallback" for e in events),
        "upstream": "UNKNOWN",
    }


def metrics(session):
    runs = list(session.investigations.values())
    spans = [e for r in runs for e in r["events"]]
    return {
        "classification": LIVE,
        "window": "last four retained session investigations",
        "investigations": len(runs),
        "statuses": dict(Counter(r["status"] for r in runs)),
        "modes": dict(Counter(r["mode"] for r in runs)),
        "latency_ms": sorted(r["duration_ms"] for r in runs) or None,
        "tool_calls": sum(r["tool_calls"] for r in runs),
        "denied": sum(e.get("authorized") is False for e in spans),
        "verified_claims": sum(len(r["claims"]) for r in runs),
        "rejected_claims": sum(len(r["rejected"]) for r in runs),
        "incomplete_traces": sum(r["telemetry"] != "COMPLETE" for r in runs),
        "controlled_runs": len(session.experiments),
    }


def resilience(gateway, session):
    require("mirror:read" in session.permissions, 403)

    def build():
        g = graph(gateway, session)
        impacts = {}
        for node in sorted(set(g) - set(CAPS)):
            impacts[node] = [
                k for k, v in capabilities(g, {node}).items() if v == "UNAVAILABLE"
            ]
        return {
            "classification": CONFIG,
            "impact": impacts,
            "capabilities": capabilities(g),
            "providers": providers(gateway, session),
            "retained_metrics": metrics(session),
            "evidence_ids": [d["evidence_id"] for _, _, d in g.edges(data=True)],
            "observations": [
                {
                    "trace_id": r["investigation_id"],
                    "mode": r["mode"],
                    "duration_ms": r["duration_ms"],
                    "spans": [
                        {
                            "trace_id": e["trace_id"],
                            "span_id": e["span_id"],
                            "latency_ms": e["latency_ms"],
                        }
                        for e in r["events"]
                    ],
                }
                for r in session.investigations.values()
            ],
            "controlled": [
                {"run_id": k, "classification": CONTROL, "comparison": v["comparison"]}
                for k, v in session.experiments.items()
            ],
            "summary": "Modeled loss of Gemini removes "
            + ", ".join(impacts["gemini"])
            + ". Offline planning remains available. Losing Aegis removes "
            + ", ".join(impacts["aegis"])
            + ". Upstream independence is unknown.",
        }

    with session.lock:
        proposed = build()
        return verify_mirror(proposed, build, session)
