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
        self.events.append(event)
        try:
            yield event
        except Exception as exc:
            event.update(outcome="failed", error=type(exc).__name__)
            raise
        finally:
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
    retained = gate.call("validator", "simulation", id=original.simulation_id)
    data = retained.findings
    require(retained == original and data["failed_dependency_ids"] == [target])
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
            claim_id=gate.id + ":" + metric,
            subject=target,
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
