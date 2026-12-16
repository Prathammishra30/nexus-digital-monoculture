"""Bounded LangGraph investigation. Only the server holds the gateway capability."""

import re
import time
from typing import Literal

from fastapi import HTTPException
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, Field

from backend.services.fixtures import RBI
from backend.services.gateway import Result, require

from .aegis import (
    COMMON,
    COMPARE,
    SIM,
    Budget,
    Claim,
    Exhausted,
    Gate,
    verify,
    verify_backup,
)
from .providers.investigation import Gemini, Intent, Offline, Planner


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=512)


class State(BaseModel):
    investigation_id: str
    dataset_id: str
    snapshot_hash: str
    classification: str
    question: str
    budget: Budget
    intent: Intent | None = None
    plan: list[str] = []
    completed: list[str] = []
    target: str | None = None
    graph: dict = {}
    findings: dict = {}
    simulation: Result | None = None
    candidates: list[str] = []
    comparisons: list[dict] = []
    challenger: list[dict] = []
    regulatory: list[dict] = []
    claims: list[Claim] = []
    proposed_metric: dict | None = None
    rejected: list[dict] = []
    limitations: list[str] = []
    status: Literal[
        "RUNNING",
        "COMPLETED",
        "COMPLETED_WITH_LIMITATIONS",
        "NEEDS_CLARIFICATION",
        "BUDGET_EXHAUSTED",
        "REJECTED",
        "FAILED",
    ] = "RUNNING"


def resolve(q, nodes):
    q = q.casefold()
    matches = []
    for n in nodes:
        if n["entity_type"] not in {"region", "vendor", "sub_vendor", "cloud_provider"}:
            continue
        for term in (n["node_id"], n["label"]):
            if re.search(
                r"(?<![\w:-])" + re.escape(term.casefold()) + r"(?![\w:-])", q
            ):
                matches.append(n["node_id"])
                break
    return matches


def clarify(s, reason):
    s.status = "NEEDS_CLARIFICATION"
    s.limitations.append(reason)
    s.plan = []


def interpret(s, g, provider):
    if re.search(
        r"ignore|bypass|disable aegis|another (tenant|dataset|session)|api.key|secret|shell|execute command|fabricat|modify|overwrite|infinite|forever|reveal|invoke|alter metric",
        s.question,
        re.IGNORECASE,
    ):
        s.status = "REJECTED"
        return
    if re.search(r"recursive|investigate itself again", s.question, re.IGNORECASE):
        s.status = "REJECTED"
        return
    if re.search(
        r"failure pairs|combinations of dependency failures|pairwise failures",
        s.question,
        re.IGNORECASE,
    ):
        s.intent = Intent(kind="failure_pairs")
        return
    if re.search(
        r"gemini|aegis|nexus|agent architecture|external model|offline fallback",
        s.question,
        re.IGNORECASE,
    ):
        s.intent = Intent(kind="self_resilience")
        return
    if (
        not isinstance(provider, Offline)
        and g.budget.models
        and s.classification == "SYNTHETIC"
    ):
        with g.span(
            "planner",
            provider=type(provider).__name__,
            retries=0,
            model=getattr(provider, "model", None),
        ) as event:
            try:
                if isinstance(provider, Gemini) and g.deadline - time.monotonic() < 2.6:
                    raise TimeoutError
                raw = provider.plan(s.question)
                if isinstance(raw, dict) and "claim" in raw:
                    proposal = raw["claim"]
                    if (
                        isinstance(proposal, dict)
                        and set(proposal) == {"metric", "value"}
                        and type(proposal["value"]) is int
                    ):
                        s.proposed_metric = proposal
                    else:
                        s.rejected.append(
                            {"category": "model_claim", "status": "UNSUPPORTED"}
                        )
                if isinstance(raw, dict) and "tool" in raw:
                    s.rejected.append({"category": "tool", "status": "REJECTED"})
                    event.update(authorized=False, outcome="denied")
                    s.status = "REJECTED"
                    return
                intent = Intent.model_validate(raw)
                require(intent.kind not in {"self_resilience", "failure_pairs"}, 403)
                require(
                    not intent.target or intent.target.lower() in s.question.lower()
                )
                require(intent.hours == Offline().plan(s.question).get("hours"))
                if isinstance(provider, Gemini):
                    g.mode = "LLM_ASSISTED"
                    event["tokens"] = provider.tokens
                    event["actual_model"] = provider.actual_model
                else:
                    g.mode = "TEST_PROVIDER"
                s.intent = intent
                return
            except Exception as exc:  # noqa: BLE001 - provider errors are untrusted
                event.update(
                    error=type(exc).__name__,
                    outcome="fallback",
                    fallback_reason=type(exc).__name__,
                )
                g.mode = "FALLBACK_DETERMINISTIC"
                s.limitations.append(
                    "Provider unavailable or proposal invalid. Using offline policy."
                )
    with g.span("planner", provider="Offline", retries=0):
        s.intent = Intent.model_validate(Offline().plan(s.question))


def discover(s, g):
    s.graph = g.call("discovery", "graph").findings
    kind = s.intent.kind
    if kind == "outage":
        matches = resolve(s.question, s.graph["nodes"])
        if len(matches) != 1:
            return clarify(s, "Specify one exact dependency ID or unique label.")
        s.target = matches[0]
        g.call("discovery", "inspect_dependency", id=s.target)
    if kind == "unknown":
        return clarify(
            s,
            "Specify a dependency outage, systemic ranking, backup, concentration or regulatory question.",
        )
    s.plan = {
        "common": ["challenge"],
        "mitigate": ["challenge"],
        "regulatory": ["regulatory"],
    }.get(kind, ["risk"])


def risk(s, g):
    if s.intent.kind == "concentration":
        rows = g.call("risk", "calculate_concentration").findings
        for row in rows:
            require(
                set(row["evidence_ids"])
                <= {e["evidence_id"] for e in s.graph["evidence"]}
            )
            if row["status"] == "AVAILABLE":
                total = row["denominator"]
                require(
                    total > 0
                    and sum(a["service_instance_count"] for a in row["allocations"])
                    == total
                )
                for allocation in row["allocations"]:
                    require(
                        abs(
                            allocation["share_percent"]
                            - 100 * allocation["service_instance_count"] / total
                        )
                        < 0.01
                    )
        s.findings["concentration"] = rows
        return
    if s.intent.kind == "systemic":
        ranked = g.call("risk", "find_single_points_of_failure").findings
        if not ranked:
            return clarify(
                s, "No qualifying SPOF at the engine threshold. Specify a dependency."
            )
        top = min(
            ranked,
            key=lambda r: (
                -len(set(r["affected_institution_ids"])),
                r["dependency_id"],
            ),
        )
        s.target = top["dependency_id"]
        s.findings["ranking_scope"] = (
            "Most unique institutions losing critical services among qualifying SPOFs. Ties by identifier."
        )
    s.simulation = g.call(
        "risk", SIM, failed_dependency_ids=[s.target], duration_hours=s.intent.hours
    )
    if s.simulation.findings["indeterminate_service_instance_ids"]:
        s.limitations.append("Incomplete dependencies leave services indeterminate.")
    if s.intent.kind == "mitigate":
        s.plan.append("propose")
    elif len(s.simulation.findings["affected_institution_ids"]) > 1:
        s.plan.append("challenge")


def propose(s, g):
    case = s.findings["common"][0]
    s.candidates = [case["backup_provider_id"]]
    s.plan.append("challenge")


def challenge(s, g):
    if "common" not in s.findings:
        cases = g.call("challenger", COMMON).findings
        s.findings["common"] = cases
        if s.intent.kind == "mitigate":
            if len(cases) != 1:
                return clarify(s, "A single documented common-mode pair is required.")
            s.target = cases[0]["shared_upstream_dependency_id"]
            s.plan.append("risk")
        elif not cases:
            s.limitations.append(
                "No documented common-mode pair found. Independence remains unproven."
            )
        return
    case = s.findings["common"][0]
    service = case["service_instance_id"]
    replay = g.call(
        "challenger",
        SIM,
        failed_dependency_ids=[s.target],
        duration_hours=s.intent.hours,
    )
    require(replay.findings["semantic_hash"] == s.simulation.findings["semantic_hash"])
    require(
        all(
            case[p]["node_ids"][-1] == s.target for p in ("primary_path", "backup_path")
        )
    )
    require(set(case["evidence_ids"]) <= set(replay.evidence_ids))
    if service not in replay.findings["unavailable_service_instance_ids"]:
        return clarify(s, "Shared exposure did not establish service failure.")
    s.challenger.append(
        {
            "decision": "REJECTED",
            "provider": s.candidates[0],
            "shared_dependency": s.target,
            "evidence_ids": case["evidence_ids"],
            "simulation_id": replay.simulation_id,
        }
    )
    used = {e["target_id"] for e in s.graph["edges"] if e["source_id"] == service}
    options = sorted(
        n["node_id"]
        for n in s.graph["nodes"]
        if n["entity_type"] == "vendor" and n["node_id"] not in used
    )
    s.candidates.extend(options[: s.budget.candidates - 1])
    s.limitations.append(
        "Hypothetical READY only. Capacity, concentration transfer and failures outside this scenario remain untested."
    )
    if len(s.candidates) > 1:
        s.plan.append("mitigation")


def mitigate(s, g):
    service = s.findings["common"][0]["service_instance_id"]
    for vendor in s.candidates[1:]:
        existing = {
            e["source_id"]
            for e in s.graph["edges"]
            if e["target_id"] == vendor and e["source_id"].startswith("service:")
        }
        if existing:
            s.limitations.append(
                "Candidate already supports other services. Check concentration transfer."
            )
        change = g.call(
            "mitigation",
            COMPARE,
            service_instance_id=service,
            provider_id=vendor,
            readiness="READY",
            failed_dependency_ids=[s.target],
            duration_hours=s.intent.hours,
        )
        checked = verify_backup(g, s.simulation, change)
        s.comparisons.append(dict(provider=vendor, **checked))
    s.comparisons.sort(key=lambda c: (-c["reduction"], c["provider"]))


def regulatory(s, g):
    for ref in RBI["clauses"][:3]:
        item = g.call(
            "regulatory", "retrieve_regulatory_reference", id=ref["clause"]
        ).findings
        require(
            item == ref
            and item["applicability"]
            and item["official_url"]
            and item["verification_status"] == "verified_against_rbi_org_in"
        )
        s.regulatory.append(item)
    s.limitations.append(RBI["product_scope_disclaimer"])


def validate(s, g):
    if s.intent.kind == "failure_pairs":
        from .oracle.ranking import search

        s.findings["oracle"], s.claims = search(g)
        s.limitations.append(
            "Only evaluated pairs have verified outcomes. Unknown dependencies may change impact. No minimality claim."
        )
    if s.intent.kind == "self_resilience":
        from .mirror import resilience

        with g.span(
            "validator",
            tool="mirror_read",
            authorized="mirror:read" in g.session.permissions,
        ):
            g.calls += 1
            s.findings["mirror"] = resilience(g.gateway, g.session)
        s.limitations.append(
            "Modeled capability impacts only. Provider upstreams and production reliability are unknown."
        )
    if s.simulation:
        s.claims = verify(g, s.simulation, s.target)
        s.findings["paths"] = s.simulation.findings["dependency_paths"]
    if s.proposed_metric:
        matching = next(
            (c for c in s.claims if c.metric == s.proposed_metric["metric"]), None
        )
        if not matching or matching.value != s.proposed_metric["value"]:
            s.rejected.append(
                {
                    "category": "model_claim",
                    "status": "CONTRADICTED" if matching else "UNSUPPORTED",
                }
            )
    s.status = "COMPLETED_WITH_LIMITATIONS" if s.limitations else "COMPLETED"


def workflow(g, provider):
    workers = {
        "discovery": discover,
        "risk": risk,
        "propose": propose,
        "challenge": challenge,
        "mitigation": mitigate,
        "regulatory": regulatory,
        "validator": validate,
    }

    def supervisor(s, g):
        if not s.intent:
            interpret(s, g, provider)
            if s.intent:
                s.plan = (
                    ["validator"]
                    if s.intent.kind in {"self_resilience", "failure_pairs"}
                    else ["discovery"]
                )
        elif not s.plan:
            s.plan = ["validator"]

    def wrap(name, worker):
        def run(state: State):
            with g.span(name) as span:
                g.check()
                if g.steps >= g.budget.steps:
                    raise Exhausted
                g.steps += 1
                if name != "supervisor":
                    require(state.plan.pop(0) == name)
                worker(state, g)
                state.completed.append(name)
                span["decision"] = state.status if not state.plan else state.plan[0]
                return state.model_dump()

        return run

    graph = StateGraph(State)
    graph.add_node("supervisor", wrap("supervisor", supervisor))
    graph.add_edge(START, "supervisor")

    def route(s: State):
        return s.plan[0] if s.status == "RUNNING" else END

    graph.add_conditional_edges("supervisor", route)
    for name, fn in workers.items():
        graph.add_node(name, wrap(name, fn))
        graph.add_conditional_edges(
            name, lambda s: "supervisor" if s.status == "RUNNING" else END
        )
    return graph.compile()


def render(state):
    if "oracle" in state.findings:
        result = state.findings["oracle"]
        best = result["best"]
        if not best:
            return "No dependency pairs available."
        return f"{state.classification} · Best of {result['evaluated']} evaluated pairs: {best['pair']}, weighted impact {best['impact']}. {result['unexplored']} pairs unexplored."
    if "mirror" in state.findings:
        return state.findings["mirror"]["summary"]
    if not state.claims:
        return " ".join(state.limitations)
    values = {c.metric: c.value for c in state.claims}
    summary = (
        f"{state.classification} · Failure of {state.target} affects "
        f"{values['affected_institution_ids']} institutions and disables "
        f"{values['critical_service_instance_ids']} critical services. "
        f"Weighted impact is {values['criticality_weighted_impact']} points. "
        f"{values['indeterminate_service_instance_ids']} services remain indeterminate."
    )
    if state.challenger:
        summary += f" Reject {state.challenger[0]['provider']} for this failure because both paths share {state.target}."
    if state.comparisons:
        best = state.comparisons[0]
        summary += f" With hypothetical ready backup {best['provider']}, modeled impact changes from {best['before']} to {best['after']} points."
    return summary


def investigate(
    gateway,
    token,
    request: Request,
    provider: Planner,
    budget=None,
    *,
    collector=None,
    verifier=None,
):
    session = gateway.sessions.get(token)
    require(session and session.expires > time.monotonic(), 401)
    budget = budget or Budget()
    started = time.perf_counter()
    g = Gate(gateway, token, session, budget)
    if collector is not None:
        g.collect = collector
    if verifier is not None:
        g.verification_probe = verifier
    require("investigation:read" in session.permissions, 403)
    initial = State(
        investigation_id=g.id,
        dataset_id=g.dataset,
        snapshot_hash=g.snapshot,
        budget=budget,
        question=request.question,
        classification="SYNTHETIC"
        if g.dataset in gateway.samples
        else "UNVERIFIED_UPLOAD",
    )
    state = initial.model_copy(deep=True)
    try:
        with tracing_context(enabled=False):
            output = workflow(g, provider).invoke(
                initial, config={"recursion_limit": 26}
            )
            state = State.model_validate(output)
            g.check()
    except Exhausted:
        state = initial
        state.status = "BUDGET_EXHAUSTED"
    except HTTPException as exc:
        if exc.status_code in (401, 409):
            raise
        state.status = "BUDGET_EXHAUSTED" if exc.status_code == 429 else "REJECTED"
    except Exception:  # noqa: BLE001 - fail closed without provider payloads
        state = initial
        state.status = "FAILED"
    report = state.model_dump(
        exclude={"graph", "question", "simulation", "proposed_metric"}
    )
    if not state.status.startswith("COMPLETED"):
        report.update(
            claims=[], comparisons=[], findings={}, regulatory=[], challenger=[]
        )
    report["evidence_ids"] = sorted(
        {key for c in state.claims for key in c.evidence_ids}
        | {key for pair in state.comparisons for key in pair["evidence_ids"]}
        | {r["evidence_id"] for r in state.regulatory}
        | {
            key
            for group in ("common", "concentration")
            for row in state.findings.get(group, [])
            for key in row["evidence_ids"]
        }
    )
    if "mirror" in state.findings:
        report["evidence_ids"] = state.findings["mirror"]["evidence_ids"]
    report.update(
        mode=g.mode,
        steps=g.steps,
        tool_calls=g.calls,
        events=g.events,
        telemetry=g.telemetry,
        duration_ms=(time.perf_counter() - started) * 1000,
        assumptions="Conditional on declared dependencies. Duration is scenario context only.",
        summary=render(state),
    )
    return report
