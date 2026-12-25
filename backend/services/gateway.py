"""Shared policy and execution boundary for HTTP and scoped callers."""

import csv
import hashlib
import io
import json
import re
import secrets
import time
import unicodedata
from collections import deque
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import BoundedSemaphore, RLock
from uuid import uuid4

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from discovery_engine.institution_register import load_register_into_graph
from graph import NetworkXGraphStore, snapshot_from_store
from nexus_domain import (
    ComputationLimit,
    GraphSnapshot,
    InstitutionVendorRegister,
    MitigationRequest,
    SimulationRequest,
    node_ids_for_record,
)
from risk_engine import CounterfactualEngine, RegisterConcentrationAnalyzer

from .fixtures import RBI, fixtures
from .ledger import CAPS, Ledger, digest

deadline = ContextVar("deadline", default=None)


def check_deadline():
    until = deadline.get()
    if until is not None and time.monotonic() >= until:
        raise HTTPException(429, "Budget exhausted")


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
    duration_hours: float | None = Field(None, gt=0, le=8760, strict=True)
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
    tenant_id: str = "synthetic-demo"
    principal_id: str = "anonymous"
    roles: frozenset = field(default_factory=frozenset)
    mfa_verified: bool = False
    auth_mode: str = "demo"
    experiments: dict = field(default_factory=dict)
    trials: deque = field(default_factory=deque)
    investigations: dict = field(default_factory=dict)
    chat_starts: deque = field(default_factory=deque)
    starts: deque = field(default_factory=deque)
    runs: dict = field(default_factory=dict)
    lock: RLock = field(default_factory=RLock)
    calls: deque = field(default_factory=deque)
    durable: bool = False
    revision: int = 0
    replay: dict = field(default_factory=dict)
    graph_result: Result | None = None


def require(condition, status=422):
    if not condition:
        raise HTTPException(status, "Operation rejected")


def safe_spreadsheet_cell(value: str) -> bool:
    # Reject formula prefixes even after spreadsheet-style width normalization.
    text = unicodedata.normalize("NFKC", value)
    return not re.match(
        r"^[\s\x00-\x1f\ufeff\u200b-\u200f\u202a-\u202e\u2060]*[=+@-]", text
    )


def ingest(body, media, owner):
    text = body.decode("utf-8-sig")
    if media == "text/csv":
        reader = csv.DictReader(io.StringIO(text), strict=True)
        require(
            reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames)
        )
        rows = []
        for row in reader:
            require(len(rows) < 80)
            rows.append(row)
    else:
        require(media == "application/json", 415)

        def unique(pairs):
            require(len(dict(pairs)) == len(pairs))
            return dict(pairs)

        rows = json.loads(text, object_pairs_hook=unique)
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
                    and safe_spreadsheet_cell(v)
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
    def __init__(self, mode, directory=None):
        require(mode in ("LOCAL_DEMO", "PUBLIC_DEMO"), 503)
        self.mode = mode
        self.samples = fixtures()
        self.ledger = Ledger(directory, mode) if directory else None
        self.sessions = {}
        self.tenant_cache = {}
        self.audit = deque(maxlen=256)
        self.lock = RLock()
        self.slots = BoundedSemaphore(4)

    def permissions(self):
        scopes = {p for _, p in TOOLS.values()} | {
            "mirror:read",
            "mirror:experiment",
            "oracle:rank",
        }
        if self.mode == "PUBLIC_DEMO":
            scopes.discard("dataset:write")
        return frozenset(scopes)

    def _recover(self, token):
        if (
            not self.ledger
            or not token
            or not re.fullmatch(r"[\w-]{43}", token, flags=re.ASCII)
        ):
            return None
        saved = self.ledger.restore(token)
        if not saved:
            return None
        row, records = saved
        graph = GraphSnapshot.model_validate_json(row["graph"])
        require(graph.snapshot_hash == row["snapshot"], 409)
        require(
            row["dataset"] in self.samples
            and self.samples[row["dataset"]].snapshot_hash == graph.snapshot_hash,
            409,
        )
        ctx = Session(
            row["dataset"],
            graph,
            self.permissions(),
            time.monotonic() + (row["expires"] - time.time()),
            owner=row["owner"],
            durable=True,
            revision=row["revision"],
        )
        for record in records:
            kind, key = record["kind"], record["record_id"]
            data = json.loads(record["data"])
            if kind == "runs":
                result = Result.model_validate(data)
                require(
                    result.snapshot_hash == graph.snapshot_hash
                    and result.dataset_id == ctx.dataset
                    and result.simulation_id == key,
                    409,
                )
                modified = record["modified"]
                data = (
                    result,
                    GraphSnapshot.model_validate_json(modified) if modified else None,
                )
                if record["replay_key"]:
                    ctx.replay[record["replay_key"]] = (record["fingerprint"], key)
            if kind == "investigations":
                require(
                    data["snapshot_hash"] == graph.snapshot_hash
                    and data["dataset_id"] == ctx.dataset
                    and data["investigation_id"] == key,
                    409,
                )
            getattr(ctx, kind)[key] = data
        return ctx

    def resolve(self, token):
        with self.lock:
            ctx = self.sessions.get(token)
            if ctx is None:
                ctx = self._recover(token)
                if ctx is not None:
                    self._prune()
                    require(len(self.sessions) < 32, 429)
                    self.sessions[token] = ctx
            require(ctx and ctx.expires > time.monotonic(), 401)
            return ctx

    def _prune(self):
        for token, ctx in list(self.sessions.items()):
            if ctx.expires <= time.monotonic():
                self.sessions.pop(token)

    def sweep(self):
        with self.lock:
            self._prune()
        if self.ledger:
            with self.ledger.transaction() as db:
                self.ledger.prune(db)

    def forget(self, ctx):
        check_deadline()
        if ctx.durable:
            self.ledger.delete(ctx.owner)
            ctx.durable = False
        ctx.replay.clear()
        ctx.graph_result = None
        if ctx.tenant_id != "synthetic-demo":
            self.tenant_cache.pop((ctx.tenant_id, ctx.graph.snapshot_hash), None)
        ctx.runs.clear()
        ctx.investigations.clear()
        ctx.experiments.clear()

    def revoke(self, token):
        ctx = self.resolve(token)
        with ctx.lock:
            self.forget(ctx)
            ctx.expires = 0
            with self.lock:
                self.sessions.pop(token, None)

    def retain(self, ctx, kind, key, data, modified=None, replay=None):
        """Caller holds the session lock. Publish only after a successful commit."""
        require(ctx.expires > time.monotonic(), 401)
        check_deadline()
        if ctx.durable:
            payload = data.model_dump(mode="json") if kind == "runs" else data
            self.ledger.append(ctx, kind, key, payload, modified, replay)
        records = getattr(ctx, kind)
        if len(records) >= CAPS[kind]:
            old = next(iter(records))
            records.pop(old)
            if kind == "runs":
                ctx.replay = {k: v for k, v in ctx.replay.items() if v[1] != old}
        if replay:
            ctx.replay[replay[0]] = (replay[1], key)
        records[key] = (
            (data.model_copy(deep=True), modified) if kind == "runs" else data
        )

    def issue(self, dataset="register-v1", parent=None, scopes=None):
        with self.lock:
            now = time.monotonic()
            self._prune()
            check_deadline()
            # Reserve one transient slot for a controlled child at capacity.
            require(len(self.sessions) < (32 if parent is None else 33), 429)
            if parent is None:
                require(dataset in self.samples, 404)
                context = Session(
                    dataset, self.samples[dataset], self.permissions(), now + 900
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
            if parent is None and self.ledger:
                self.ledger.create(token, context)
                context.durable = True
            self.sessions[token] = context
            return token

    def execute(
        self, token, name, args, body=b"", request_id=None, idempotency_key=None
    ):
        start = time.time()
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
            context = self.resolve(token)
            event.update(context=context.owner, snapshot=context.graph.snapshot_hash)
            require(name in TOOLS and TOOLS[name][1] in context.permissions, 403)
            event["authorized"] = True
            with context.lock:
                now = time.monotonic()
                check_deadline()
                require(context.expires > now, 401)
                while context.calls and context.calls[0] < now - 60:
                    context.calls.popleft()
                require(len(context.calls) < 40, 429)
                context.calls.append(now)
                require(len(json.dumps(args)) <= 65536, 413)
                arg = TOOLS[name][0].model_validate(args)
                replay = None
                if idempotency_key is not None and isinstance(arg, Failure):
                    require(re.fullmatch(r"[a-zA-Z0-9._-]{1,96}", idempotency_key))
                    encoded = json.dumps(
                        [context.graph.snapshot_hash, name, arg.model_dump()],
                        sort_keys=True,
                    )
                    key = digest(idempotency_key).hex()
                    fingerprint = digest(encoded).hex()
                    if key in context.replay:
                        previous, run_id = context.replay[key]
                        require(previous == fingerprint, 409)
                        event.update(status="replayed", investigation_id=run_id)
                        return context.runs[run_id][0].model_copy(deep=True)
                    replay = (key, fingerprint)
                require(self.slots.acquire(blocking=False), 429)
                try:
                    output = self._run(
                        context, name, arg, body, event["investigation_id"], replay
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

    def _run(self, ctx, name, arg, body, run, replay=None):
        graph = ctx.graph
        modified = None
        if name == "upload":
            require(len(body) <= 65536, 413)
            graph, data = ingest(body, arg.id, ctx.owner)
            require(ctx.expires > time.monotonic(), 401)
            self.forget(ctx)
            ctx.dataset, ctx.graph = uuid4().hex, graph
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
            cache_key = (ctx.tenant_id, graph.snapshot_hash)
            cached = self.tenant_cache.get(cache_key)
            if cached is not None:
                return cached.model_copy(
                    deep=True, update={"investigation_id": run, "dataset_id": ctx.dataset}
                )
            if (
                ctx.graph_result
                and ctx.graph_result.snapshot_hash == graph.snapshot_hash
            ):
                return ctx.graph_result.model_copy(
                    deep=True, update={"investigation_id": run}
                )
            data = graph
        elif name == "inspect_dependency":
            data = graph.node_by_id.get(arg.id)
            require(data, 404)
        elif name == "get_graph_summary":
            analyzer = RegisterConcentrationAnalyzer(graph)
            data = dict(
                critical_allocations={
                    n.node_id: analyzer.critical_service_percentage_on_vendor(n.node_id)
                    for n in graph.nodes
                    if n.entity_type.value == "vendor"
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
        value = (
            data.model_dump(mode="json")
            if isinstance(data, BaseModel)
            else jsonable_encoder(data)
        )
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
            self.retain(ctx, "runs", run, result, modified, replay)
        elif name == "graph":
            ctx.graph_result = result.model_copy(deep=True)
            if len(self.tenant_cache) >= 64:
                self.tenant_cache.pop(next(iter(self.tenant_cache)))
            self.tenant_cache[(ctx.tenant_id, graph.snapshot_hash)] = result.model_copy(deep=True)
        return result
