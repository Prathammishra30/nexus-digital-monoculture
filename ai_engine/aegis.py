"""Trusted, per-run authorization and independent metric checks."""

import json
import time
from contextlib import contextmanager
from typing import Literal
from uuid import uuid4

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from backend.services.gateway import TOOLS, require, tool_contracts

SIM = "simulate_dependency_failure"
COMMON = "detect_common_mode_failure"
COMPARE = "compare_mitigation"
SCOPES = {
    "oracle": {"graph"},
    "discovery": {"graph", "inspect_dependency"},
    "risk": {
        "get_graph_summary",
        "calculate_concentration",
        "find_single_points_of_failure",
        SIM,
        "minimal",
    },
    "mitigation": {COMPARE},
    "challenger": {COMMON, SIM, "inspect_dependency", "calculate_concentration"},
    "regulatory": {"retrieve_regulatory_reference"},
    "validator": {"retrieve_evidence", "simulation"},
}


class Budget(BaseModel, frozen=True):
    steps: int = Field(24, ge=1, le=24)
    tools: int = Field(16, ge=1, le=16)
    seconds: float = Field(8, gt=0, le=8)
    candidates: int = Field(3, ge=1, le=3)
    models: int = Field(1, ge=0, le=1)


class Exhausted(Exception):
    pass


class Gate:
    def __init__(self, gateway, token, session, budget):
        self.gateway, self.token, self.session = gateway, token, session
        self.snapshot = session.graph.snapshot_hash
        self.dataset = session.dataset
        self.id = uuid4().hex
        self.budget = budget
        self.deadline = time.monotonic() + budget.seconds
        self.events = []
        self.collect = self.events.append
        self.telemetry = "COMPLETE"
        self.verification_probe = None
        self.calls = self.steps = 0
        self.parent = None
        self.mode = "OFFLINE_DETERMINISTIC"
        self.contracts = tool_contracts()

    def check(self):
        if time.monotonic() >= self.deadline:
            raise Exhausted
        s = self.session
        require(
            self.gateway.sessions.get(self.token) is s and s.expires > time.monotonic(),
            401,
        )
        require(
            s.dataset == self.dataset and s.graph.snapshot_hash == self.snapshot, 409
        )

    @contextmanager
    def span(self, agent, **fields):
        start = time.perf_counter()
        previous = self.parent
        self.parent = uuid4().hex
        event = dict(
            sequence=len(self.events),
            trace_id=self.id,
            investigation_id=self.id,
            span_id=self.parent,
            parent_span_id=previous,
            agent=agent,
            started=time.time(),
            outcome="ok",
            **fields,
        )
        if self.telemetry == "COMPLETE":
            try:
                self.collect(event)
            except Exception:  # noqa: BLE001 - isolate sink failure
                self.telemetry = "DEGRADED"
        try:
            yield event
        except Exception as exc:
            event.update(outcome="failed", error=type(exc).__name__)
            raise
        finally:
            if agent == "validator" and "tool" not in fields:
                event["verification"] = (
                    "FAILED" if event["outcome"] == "failed" else "COMPLETED"
                )
            self.parent = previous
            event.update(
                ended=time.time(),
                mode=self.mode,
                latency_ms=(time.perf_counter() - start) * 1000,
            )

    def call(self, agent, name, **args):
        allowed = name in SCOPES.get(agent, set())
        with (
            self.span(
                agent, tool=name if allowed else "denied", authorized=False
            ) as event,
            self.session.lock,
        ):
            self.check()
            require(allowed, 403)
            model, permission = TOOLS[name]
            meta = self.contracts[name]
            require(
                permission in self.session.permissions
                and meta["effect"] in {"read", "retain investigation"},
                403,
            )
            require(len(json.dumps(args)) <= 2048)
            if self.calls >= self.budget.tools:
                raise Exhausted
            if issubclass(model, TOOLS[SIM][0]):
                require(args.get("snapshot_hash", self.snapshot) == self.snapshot, 409)
                args["snapshot_hash"] = self.snapshot
            validated = model.model_validate(args).model_dump(exclude_none=True)

            def execute(**kwargs):
                return self.gateway.execute(
                    self.token, name, kwargs, request_id=self.id
                )

            tool = StructuredTool.from_function(
                execute,
                name=name,
                description="Scoped register analysis",
                args_schema=model,
                metadata=meta,
            )
            self.calls += 1
            event.update(authorized=True, argument_fields=sorted(validated))
            if self.dataset in self.gateway.samples:
                event["arguments"] = validated
            result = tool.invoke(validated)
            self.check()
            require(
                result.dataset_id == self.dataset
                and result.snapshot_hash == self.snapshot,
                409,
            )
            event.update(
                evidence_ids=result.evidence_ids[:4], fingerprint=result.fingerprint
            )
            return result


class Claim(BaseModel, frozen=True):
    claim_id: str
    category: str = "simulation"
    subject: str
    metric: str
    value: int
    unit: str
    evidence_ids: tuple[str, ...]
    snapshot_hash: str
    simulation_id: str
    assumptions: str
    status: Literal["VERIFIED", "CONDITIONAL", "INDETERMINATE"]


def metrics(data):
    result = {}
    for key, unit in [
        ("affected_institution_ids", "institutions"),
        ("critical_service_instance_ids", "services"),
        ("indeterminate_service_instance_ids", "services"),
        ("unavailable_service_instance_ids", "services"),
    ]:
        ids = data[key]
        require(len(ids) == len(set(ids)))
        result[key] = (len(ids), unit)
    require(
        set(data["critical_service_instance_ids"])
        <= set(data["unavailable_service_instance_ids"])
    )
    require(
        not set(data["unavailable_service_instance_ids"])
        & set(data["indeterminate_service_instance_ids"])
    )
    result["criticality_weighted_impact"] = (
        data["criticality_weighted_impact"],
        "criticality points",
    )
    return result


def reconcile(graph, data):
    unavailable = set(data["unavailable_service_instance_ids"])
    owners = {
        e.source_id
        for e in graph.edges
        if e.target_id in unavailable and e.source_id.startswith("institution:")
    }
    weights = {
        node.node_id: node.metadata_dict.get("criticality")
        for node in graph.nodes
        if node.node_id in unavailable
    }
    require(owners == set(data["affected_institution_ids"]))
    require(all(type(w) is int and 1 <= w <= 5 for w in weights.values()))
    require(
        set(weights) == unavailable
        and sum(weights.values()) == data["criticality_weighted_impact"]
    )
    require(
        {i for i, w in weights.items() if w >= data["criticality_threshold"]}
        == set(data["critical_service_instance_ids"])
    )


def verify(gate, original, target):
    if gate.verification_probe:
        gate.verification_probe()
    retained = gate.call("validator", "simulation", id=original.simulation_id)
    data = retained.findings
    expected = list(target) if isinstance(target, tuple) else [target]
    require(retained == original and data["failed_dependency_ids"] == expected)
    subject = " + ".join(expected)
    require(data["snapshot"]["snapshot_hash"] == gate.snapshot)
    reconcile(gate.session.graph, data)
    refs = set(data["evidence_ids"])
    registry = {e.evidence_id for e in gate.session.graph.evidence}
    require(bool(refs) and refs <= registry)
    key = min(refs)
    require(
        gate.call("validator", "retrieve_evidence", id=key).findings["evidence_id"]
        == key
    )
    conditional = bool(
        data["indeterminate_service_instance_ids"] or data["limitations"]
    )
    return [
        Claim(
            claim_id=(original.simulation_id if len(expected) > 1 else gate.id)
            + ":"
            + metric,
            subject=subject,
            metric=metric,
            value=value,
            unit=unit,
            evidence_ids=tuple(sorted(refs)),
            snapshot_hash=gate.snapshot,
            simulation_id=original.simulation_id,
            assumptions=original.assumptions,
            status="CONDITIONAL" if conditional else "VERIFIED",
        )
        for metric, (value, unit) in metrics(data).items()
    ]


def verify_backup(gate, original, result):
    saved = gate.call("validator", "simulation", id=result.simulation_id)
    require(saved == result)
    record = saved.findings
    pair = record["comparisons"][0]
    before, after = pair["baseline"], pair["modified"]
    require(before["semantic_hash"] == original.findings["semantic_hash"])
    require(before["failed_dependency_ids"] == after["failed_dependency_ids"])
    require(after["snapshot"] == record["modified_snapshot"])
    registry = {e.evidence_id for e in gate.session.graph.evidence}
    with gate.session.lock:
        gate.check()
        require(result.simulation_id in gate.session.runs, 409)
        modified = gate.session.runs[result.simulation_id][1]
    require(modified.snapshot_hash == after["snapshot"]["snapshot_hash"])
    reconcile(modified, after)
    registry.update(e.evidence_id for e in modified.evidence)
    require(set(record["evidence_ids"]) <= registry)
    old = metrics(before)["criticality_weighted_impact"][0]
    new = metrics(after)["criticality_weighted_impact"][0]
    require(pair["impact_reduction"] == old - new)
    require(
        set(pair["restored_service_ids"])
        <= set(before["unavailable_service_instance_ids"])
        - set(after["unavailable_service_instance_ids"])
    )
    return {
        "before": old,
        "after": new,
        "reduction": old - new,
        "unit": "criticality points",
        "restored": pair["restored_service_ids"],
        "evidence_ids": record["evidence_ids"],
        "simulation_id": result.simulation_id,
        "snapshot_hash": modified.snapshot_hash,
        "newly_unavailable": pair["newly_unavailable_service_ids"],
        "status": "CONDITIONAL",
    }


def verify_pair(session, baseline, fault):
    """Validate both sets against retained simulations before releasing a comparison."""

    def validated(run):
        require(
            run["snapshot_hash"] == session.graph.snapshot_hash
            and run["dataset_id"] == session.dataset
        )
        if not run["status"].startswith("COMPLETED"):
            require(not run["claims"])
            return None
        require(bool(run["claims"]))
        expected = {}
        for c in run["claims"]:
            result = session.runs[c["simulation_id"]][0]
            data = result.findings
            require(
                data["failed_dependency_ids"] == [c["subject"]]
                and c["snapshot_hash"] == result.snapshot_hash == run["snapshot_hash"]
            )
            require(
                set(c["evidence_ids"]) == set(data["evidence_ids"])
                and bool(c["evidence_ids"])
            )
            require(metrics(data)[c["metric"]] == (c["value"], c["unit"]))
            expected[c["metric"]] = c["value"]
        require(len(expected) == len(run["claims"]) == len(metrics(data)))
        return expected

    a, b = validated(baseline), validated(fault)
    require(a is not None, 503)
    return {
        "status": "VERIFIED" if b is not None else "INCOMPLETE",
        "equal": a == b if b is not None else None,
        "baseline": a,
        "fault": b,
    }


def verify_mirror(proposed, rebuild, session=None):
    # Exact allowlisted projection from the authorized retained window only.
    require(proposed == rebuild(), 422)
    require(
        session is not None
        and len(proposed["observations"]) == len(session.investigations)
    )
    for record in proposed["controlled"]:
        source = session.experiments.get(record["run_id"])
        require(source and record["comparison"] == source["comparison"])
        comparison = record["comparison"]
        require(
            comparison["fallback"]
            == (
                source["fault"]["mode"] == "FALLBACK_DETERMINISTIC"
                or source["fault"]["findings"].get("oracle", {}).get("strategy")
                == "ORACLE_FALLBACK"
            )
        )
        if comparison["equal"] is not None:
            require(
                comparison["equal"] == (comparison["baseline"] == comparison["fault"])
            )
    for evidence in proposed["observations"]:
        record = session.investigations.get(evidence["trace_id"])
        require(
            record
            and record["duration_ms"] == evidence["duration_ms"]
            and record["mode"] == evidence["mode"]
        )
        require(
            [(e["span_id"], e["latency_ms"]) for e in record["events"]]
            == [(e["span_id"], e["latency_ms"]) for e in evidence["spans"]]
        )
        require(evidence["duration_ms"] >= 0)
        require(
            all(
                span["trace_id"] == evidence["trace_id"] and span["latency_ms"] >= 0
                for span in evidence["spans"]
            )
        )
    require(
        sum(e["mode"] == "FALLBACK_DETERMINISTIC" for e in proposed["observations"])
        == proposed["retained_metrics"]["modes"].get("FALLBACK_DETERMINISTIC", 0)
    )
    return proposed
