"""Shared policy and execution boundary for HTTP and scoped callers."""

import csv
import hashlib
import io
import json
import secrets
import time
from collections import deque
from dataclasses import dataclass, field
from threading import RLock, BoundedSemaphore
from uuid import uuid4

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field
from graph import NetworkXGraphStore, snapshot_from_store
from discovery_engine.institution_register import load_register_into_graph
from nexus_domain import (
    ComputationLimit,
    InstitutionVendorRegister,
    SimulationRequest,
    MitigationRequest,
    GraphSnapshot,
    node_ids_for_record,
)
from risk_engine import CounterfactualEngine, RegisterConcentrationAnalyzer
from .fixtures import fixtures, SCENARIOS, RBI

LIMIT = ComputationLimit(
    max_failed_dependencies=4,
    max_graph_nodes=400,
    max_graph_edges=600,
    max_candidate_count=64,
    max_simulation_count=64,
    max_runtime_ms=1500,
    max_paths_per_service=4,
    max_path_depth=12,
)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Lookup(Input):
    id: str = Field(min_length=1, max_length=256)


class Failure(Input):
    failed_dependency_ids: tuple[str, ...] = Field(min_length=1, max_length=4)
    duration_hours: float | None = Field(None, gt=0, le=8760)
    snapshot_hash: str | None = None


class Backup(Failure):
    service_instance_id: str
    provider_id: str
    readiness: str = Field(max_length=16)


class Result(Input):
    dataset_id: str
    snapshot_hash: str
    classification: str
    status: str
    investigation_id: str
    simulation_id: str | None = None
    fingerprint: str
    findings: dict | list
    evidence_ids: list[str]
    assumptions: str


TOOLS = {
    "get_graph_summary": (Input, "simulation:execute"),
    "inspect_dependency": (Lookup, "dataset:read"),
    "graph": (Input, "dataset:read"),
    "calculate_concentration": (Input, "dataset:read"),
    "find_single_points_of_failure": (Input, "simulation:execute"),
    "simulate_dependency_failure": (Failure, "simulation:execute"),
    "minimal": (Lookup, "simulation:execute"),
    "detect_common_mode_failure": (Input, "simulation:execute"),
    "compare_mitigation": (Backup, "mitigation:execute"),
    "retrieve_evidence": (Lookup, "evidence:read"),
    "retrieve_regulatory_reference": (Lookup, "regulatory:read"),
    "simulation": (Lookup, "investigation:read"),
    "report": (Lookup, "report:read"),
    "upload": (Lookup, "dataset:write"),
}


@dataclass
class Session:
    dataset: str
    graph: GraphSnapshot
    permissions: frozenset
    expires: float
    owner: str = field(default_factory=lambda: uuid4().hex)
    experiments: dict = field(default_factory=dict)
    trials: deque = field(default_factory=deque)
    investigations: dict = field(default_factory=dict)
    starts: deque = field(default_factory=deque)
    runs: dict = field(default_factory=dict)
    lock: RLock = field(default_factory=RLock)
    calls: deque = field(default_factory=deque)


def require(condition, status=422):
    if not condition:
        raise HTTPException(status, "Operation rejected")


def ingest(body, media, owner):
    text = body.decode("utf-8-sig")
    if media == "text/csv":
        reader = csv.DictReader(io.StringIO(text), strict=True)
        require(
            reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames)
        )
        rows = list(reader)
    else:
        require(media == "application/json", 415)
        rows = json.loads(text)
        if isinstance(rows, dict):
            require(set(rows) == {"records"})
            rows = rows["records"]
    require(isinstance(rows, list) and 0 < len(rows) <= 80)
    for row in rows:
        require(
            isinstance(row, dict)
            and all(
                isinstance(k, str)
                and (
                    v is None
                    or type(v) is int
                    or isinstance(v, str)
                    and len(v) <= 80
                    and "../" not in v
                    and "..\\" not in v
                    and "://" not in v
                )
                for k, v in row.items()
            )
        )
        require(str(row.get("criticality")) in ("1", "2", "3", "4", "5"))
    register = InstitutionVendorRegister(records=rows)
    seen, identities = set(), {}
    for record in register.records:
        ids = node_ids_for_record(record)
        require(ids.service_id not in seen)
        seen.add(ids.service_id)
        for key, label in [
            (ids.vendor_id, (record.vendor, record.vendor_category)),
            (ids.institution_id, record.institution),
            (ids.sub_vendor_id, record.sub_vendor),
            (ids.hosting_region_id, record.hosting_region),
        ]:
            require(identities.setdefault(key, label) == label)
    store = NetworkXGraphStore()
    summary = load_register_into_graph(register, store)
    graph = snapshot_from_store(store, owner_id=owner, max_nodes=400, max_edges=600)
    CounterfactualEngine(graph)
    return graph, dict(
        summary.model_dump(),
        synthetic=all(n.synthetic for n in graph.nodes),
        validation=["Unverified declarations", "Hosting and readiness require review"],
    )


def tool_contracts():
    return {
        name: dict(
            input_schema=model.model_json_schema(),
            output_schema=Result.model_json_schema(),
            permission=permission,
            dataset_scope="current session snapshot",
            budget=LIMIT.model_dump(),
            evidence="snapshot registry",
            effect="replace dataset"
            if name == "upload"
            else "retain investigation"
            if issubclass(model, Failure)
            else "read",
        )
        for name, (model, permission) in TOOLS.items()
    }


class Gateway:
    def __init__(self, mode):
        require(mode in ("LOCAL_DEMO", "PUBLIC_DEMO"), 503)
        self.mode = mode
        self.samples = fixtures()
        self.sessions = {}
        self.audit = deque(maxlen=256)
        self.lock = RLock()
        self.slots = BoundedSemaphore(4)

    def issue(self, dataset="register-v1", parent=None, scopes=None):
        with self.lock:
            now = time.monotonic()
            self.sessions = {k: v for k, v in self.sessions.items() if v.expires > now}
            require(len(self.sessions) < 32, 429)
            if parent is None:
                require(dataset in self.samples, 404)
                permissions = {permission for _, permission in TOOLS.values()} | {"mirror:read","mirror:experiment","oracle:rank"}
                if self.mode == "PUBLIC_DEMO":
                    permissions.discard("dataset:write")
                context = Session(
                    dataset, self.samples[dataset], frozenset(permissions), now + 900
                )
            else:
                original = self.sessions.get(parent)
                require(original and set(scopes) <= original.permissions, 403)
                context = Session(
                    original.dataset,
                    original.graph,
                    frozenset(scopes),
                    original.expires,
                )
            token = secrets.token_urlsafe(32)
            self.sessions[token] = context
            return token

    def execute(self, token, name, args, body=b"", request_id=None):
        start = time.time()
        context = self.sessions.get(token)
        event = dict(
            request_id=request_id or uuid4().hex,
            investigation_id=uuid4().hex,
            started=start,
            tool=name,
            authorized=False,
            limits=LIMIT.model_dump(),
            status="failed",
            evidence_ids=[],
        )
        try:
            require(context and context.expires > time.monotonic(), 401)
            event.update(context=context.owner, snapshot=context.graph.snapshot_hash)
            require(name in TOOLS and TOOLS[name][1] in context.permissions, 403)
            event["authorized"] = True
            with context.lock:
                now = time.monotonic()
                while context.calls and context.calls[0] < now - 60:
                    context.calls.popleft()
                require(len(context.calls) < 40, 429)
                context.calls.append(now)
                require(len(json.dumps(args)) <= 65536, 413)
                arg = TOOLS[name][0].model_validate(args)
                require(self.slots.acquire(blocking=False), 429)
                try:
                    output = self._run(
                        context, name, arg, body, event["investigation_id"]
                    )
                finally:
                    self.slots.release()
                event.update(
                    status="ok",
                    snapshot=output.snapshot_hash,
                    evidence_ids=output.evidence_ids[:8],
                )
                return output
        except Exception as exc:
            event["error_category"] = type(exc).__name__
            raise
        finally:
            event.update(ended=time.time(), duration_ms=(time.time() - start) * 1000)
            self.audit.append(event)

    def _run(self, ctx, name, arg, body, run):
        graph = ctx.graph
        modified = None
        if name == "upload":
            require(len(body) <= 65536, 413)
            graph, data = ingest(body, arg.id, ctx.owner)
            ctx.dataset, ctx.graph = uuid4().hex, graph
            ctx.runs.clear()
            ctx.investigations.clear()
            ctx.experiments.clear()
        elif name in ("simulation", "report"):
            stored = ctx.runs.get(arg.id)
            require(stored, 404)
            return stored[0].model_copy(deep=True)
        elif name == "retrieve_evidence":
            sources = [graph] + [g for _, g in ctx.runs.values() if g]
            match = next(
                (
                    (g, e)
                    for g in sources
                    for e in g.evidence
                    if e.evidence_id == arg.id
                ),
                None,
            )
            require(match, 404)
            graph, data = match
        elif name == "retrieve_regulatory_reference":
            data = next((e for e in RBI["clauses"] if e["clause"] == arg.id), None)
            require(data, 404)
        elif name == "graph":
            data = graph
        elif name == "inspect_dependency":
            data = graph.node_by_id.get(arg.id)
            require(data, 404)
        elif name == "get_graph_summary":
            analyzer = RegisterConcentrationAnalyzer(graph)
            data = dict(
                critical_allocations={
                    n.node_id: analyzer.critical_service_percentage_on_vendor(n.node_id)
                    for n in graph.nodes if n.entity_type.value == "vendor"
                },
                nodes=len(graph.nodes),
                edges=len(graph.edges),
                service_count=sum(
                    n.entity_type.value == "service" for n in graph.nodes
                ),
                institutions=analyzer.institution_direct_dependency_counts(),
                spofs=CounterfactualEngine(graph).find_single_points_of_failure(
                    limits=LIMIT
                ),
            )
        elif name == "calculate_concentration":
            data = RegisterConcentrationAnalyzer(graph).hhi_by_service_category()
        elif name == "find_single_points_of_failure":
            data = CounterfactualEngine(graph).find_single_points_of_failure(
                limits=LIMIT
            )
        elif name == "detect_common_mode_failure":
            data = CounterfactualEngine(graph).find_common_mode_failures(limits=LIMIT)
        elif name == "minimal":
            data = CounterfactualEngine(graph).minimal_failure_sets(
                arg.id, limits=LIMIT
            )
        else:
            require(arg.snapshot_hash in (None, graph.snapshot_hash), 409)
            nodes = graph.node_by_id
            require(
                all(
                    i in nodes
                    and nodes[i].entity_type.value
                    in ("vendor", "sub_vendor", "region", "cloud_provider")
                    for i in arg.failed_dependency_ids
                )
            )
            scenario = SimulationRequest(
                failed_dependency_ids=arg.failed_dependency_ids,
                duration_hours=arg.duration_hours,
                limits=LIMIT,
            )
            engine = CounterfactualEngine(graph)
            if name == "compare_mitigation":
                change = MitigationRequest(
                    interventions=[
                        dict(
                            kind="ADD_ELIGIBLE_BACKUP",
                            service_instance_id=arg.service_instance_id,
                            provider_id=arg.provider_id,
                            readiness=arg.readiness,
                            note="Hypothetical backup",
                        )
                    ],
                    scenario_requests=[scenario],
                )
                data = engine.compare_mitigation(change)
                modified = engine.apply_interventions(change)
            else:
                data = engine.simulate(scenario)
        value = jsonable_encoder(data)
        fingerprint = hashlib.sha256(
            json.dumps([graph.snapshot_hash, name, value], sort_keys=True).encode()
        ).hexdigest()
        result = Result(
            dataset_id=ctx.dataset,
            snapshot_hash=graph.snapshot_hash,
            classification="SYNTHETIC"
            if ctx.dataset in self.samples
            else "UNVERIFIED_UPLOAD",
            status="truncated"
            if getattr(data, "search_completed", True) is False
            else "computed",
            investigation_id=run,
            simulation_id=run if isinstance(arg, Failure) else None,
            fingerprint=fingerprint,
            findings=value,
            evidence_ids=sorted(
                set(graph.reference.evidence_ids)
                | set(modified.reference.evidence_ids if modified else ())
            ),
            assumptions="Conditional on modeled dependencies. Unknown hosting or readiness can leave availability indeterminate.",
        )
        if isinstance(arg, Failure):
            if len(ctx.runs) >= 6:
                ctx.runs.pop(next(iter(ctx.runs)))
            ctx.runs[run] = (result.model_copy(deep=True), modified)
        return result
