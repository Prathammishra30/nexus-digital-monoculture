import asyncio
import csv
import html
import json
import logging
import os
import sqlite3
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.services.fixtures import RBI, SCENARIOS
from backend.api.accounts import guard as account_guard
from backend.services.gateway import (
    LIMIT,
    Backup,
    Failure,
    Gateway,
    Input,
    Lookup,
    Result,
    deadline,
    require,
)
from risk_engine.counterfactual import ComputationLimitExceeded


class ErrorBody(BaseModel):
    code: str
    detail: str
    request_id: str


class Issued(BaseModel):
    access_token: str
    expires_in: int
    dataset_id: str


class Readiness(BaseModel):
    ready: bool
    storage: Literal["sqlite", "memory"]
    storage_available: bool
    fixtures_available: bool


class Scenario(BaseModel):
    id: str
    dataset_id: str
    target: str
    classification: Literal["SYNTHETIC"]
    limits: dict
    assumptions: str


ERRORS = {
    400: "Bad request",
    401: "Invalid or expired session",
    403: "Operation denied",
    404: "Record unavailable",
    405: "Method unavailable",
    409: "State conflict",
    413: "Body too large",
    415: "Unsupported media type",
    422: "Invalid input",
    429: "Budget exhausted",
    500: "Execution failed",
    503: "Service unavailable",
}
RESPONSES = {
    code: {"model": ErrorBody, "description": detail} for code, detail in ERRORS.items()
}
router = APIRouter()
logger = logging.getLogger("nexus.http")


def audit_operation(event):
    """Separate streams using normalized route templates only, never request values."""
    status = event["status"]
    route = event["route"]
    if status in {401, 403, 413, 429} or route in {"/sessions", "/sessions/current"}:
        stream = "security"
    elif event["method"] in {"POST", "DELETE"} or route == "/report":
        stream = "business"
    else:
        return
    logging.getLogger("nexus.audit." + stream).info(json.dumps({
        "timestamp": event["timestamp"],
        "correlation_id": event["correlation_id"],
        "operation": event["event"],
        "status": status,
        "outcome": "accepted" if 200 <= status < 300 else "refused_or_failed",
    }))


def error(request, status):
    body = ErrorBody(
        code=f"NEXUS_{status}",
        detail=ERRORS.get(status, "Request rejected"),
        request_id=request.state.id,
    )
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else {}
    return JSONResponse(body.model_dump(), status, headers=headers)


class Admission:
    """One process-wide rolling window, including concurrent ASGI callers."""

    def __init__(self):
        self.recent = deque()
        self.auth_failures = deque(maxlen=240)
        self.active = 0
        self.lock = Lock()

        self.per_peer = int(os.getenv("NEXUS_PEER_RPM", "240"))
        if not 1 <= self.per_peer <= 240:
            raise ValueError("Invalid request limit")

    def failed_auth(self, peer):
        with self.lock:
            self.auth_failures.append((time.monotonic(), peer))

    def enter(self, peer=None, operation="", *, identity=False):
        with self.lock:
            now = time.monotonic()
            while self.recent and self.recent[0][0] < now - 60:
                self.recent.popleft()
            while self.auth_failures and self.auth_failures[0][0] < now - 60:
                self.auth_failures.popleft()
            if identity and sum(host == peer for _, host in self.auth_failures) >= 10:
                return False
            if self.active >= 4 or len(self.recent) >= 240:
                return False
            # The process window also bounds memory and lookup cost.
            if peer is not None:
                calls = [op for _, host, op in self.recent if host == peer]
                if len(calls) >= self.per_peer:
                    return False
                if operation and calls.count(operation) >= (8 if operation == "public-session" else 30):
                    return False
            self.recent.append((now, peer, operation))
            self.active += 1
            return True

    def leave(self):
        with self.lock:
            self.active -= 1


async def bounded(request, call_next):
    try:
        async with asyncio.timeout(10):
            chunks = bytearray()
            async for chunk in request.stream():
                if len(chunks) + len(chunk) > 65536:
                    return error(request, 413)
                chunks.extend(chunk)
            request._body = bytes(chunks)
            return await call_next(request)
    except (ComputationLimitExceeded, TimeoutError):
        return error(request, 429)
    except (ValueError, csv.Error, RecursionError):
        return error(request, 422)
    except sqlite3.Error:
        return error(request, 503)
    except Exception:
        return error(request, 500)


def install(app, mode):
    app.state.gateway = Gateway(mode, os.getenv("NEXUS_STATE_DIR", ".nexus"))
    app.state.admission = Admission()

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(request, 422)

    @app.exception_handler(StarletteHTTPException)
    async def rejected(request, exc):
        return error(request, exc.status_code)

    @app.middleware("http")
    async def guard(request, call_next):
        start = time.monotonic()
        request.state.id = uuid4().hex
        scope = deadline.set(start + 10)
        admission = request.app.state.admission
        peer = request.client.host if request.client else "unknown"
        path = request.scope["path"].rstrip("/")
        operation = next(
            (op for op in ("/intelligence/chat", "/sessions", "/register/upload", "/intelligence/investigate",
                           "/observatory/simulate-provider-failure", "/report")
             if path.endswith(op)), ""
        )
        identity = "/institutional/" in path or "x-nexus-identity" in request.headers or (
            mode == "PUBLIC_DEMO" and any(part in path for part in ("/intelligence/", "/mirror/", "/oracle/"))
        )
        if mode == "PUBLIC_DEMO" and operation == "/sessions":
            operation = "public-session"
        if getattr(request.app.state, "tls_enabled", False) and request.url.scheme != "https":
            # Only trust the ASGI server's scheme, never raw forwarding headers.
            response = error(request, 403)
        elif admission.enter(peer, operation, identity=identity):
            try:
                shared = getattr(request.app.state, "shared_quota", None)
                if shared is not None and not await run_in_threadpool(
                    shared.consume, peer=peer, operation=operation
                ):
                    response = error(request, 429)
                elif any(len(request.headers.getlist(key)) > 1 for key in (
                    "authorization", "x-nexus-identity", "content-type", "content-length"
                )):
                    response = error(request, 400)
                elif request.headers.get("content-encoding", "identity").lower() != "identity":
                    response = error(request, 415)
                else:
                    accounts = getattr(request.app.state, "accounts", None)
                    denied = None
                    if accounts and path not in ("/health", "/ready", "/"):
                        denied = await account_guard(request, accounts, request.app.state.account_prefix)
                    response = error(request, denied) if denied else await bounded(request, call_next)
                if identity and response.status_code == 401:
                    admission.failed_auth(peer)
            finally:
                admission.leave()
        else:
            response = error(request, 429)
            telemetry = getattr(request.app.state, "telemetry", None)
            if telemetry is not None:
                telemetry.record_rate_limit("admission")
        deadline.reset(scope)
        headers = {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Request-ID": request.state.id,
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        }
        if not (mode == "LOCAL_DEMO" and path in {"/docs", "/docs/oauth2-redirect", "/redoc"}):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
        if getattr(request.app.state, "tls_enabled", False) and request.url.scheme == "https":
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers.update(headers)
        if response.status_code == 429:
            response.headers["Retry-After"] = "60"
        route = getattr(request.scope.get("route"), "path", "unmatched")
        method = request.method if request.method in {"GET", "POST", "DELETE", "OPTIONS", "HEAD"} else "OTHER"
        elapsed_s = time.monotonic() - start
        telemetry = getattr(request.app.state, "telemetry", None)
        if telemetry is not None:
            telemetry.record_http(method, route, response.status_code, elapsed_s)
        event = {
            "request_id": request.state.id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "correlation_id": request.state.id,
            "method": method,
            "route": route,
            "event": method + " " + route,
            "error": ERRORS.get(response.status_code, "Rejected") if response.status_code >= 400 else None,
            "status": response.status_code,
            "duration_ms": round(elapsed_s * 1000, 2),
        }
        logger.info(json.dumps(event))
        audit_operation(event)
        return response

    @app.get("/ready", response_model=Readiness, responses={503: {"model": Readiness}})
    def ready(request: Request, response: Response):
        gateway = request.app.state.gateway
        probe_start = time.perf_counter()
        ok = gateway.ledger is None or gateway.ledger.ready()
        probe_ms = (time.perf_counter() - probe_start) * 1000
        telemetry = getattr(request.app.state, "telemetry", None)
        if telemetry is not None:
            telemetry.record_db(ok, probe_ms)
        available = bool(gateway.samples)
        if not ok or not available:
            response.status_code = 503
        return Readiness(
            ready=ok and available,
            storage="sqlite" if gateway.ledger else "memory",
            storage_available=ok,
            fixtures_available=available,
        )


@router.get("/system/capabilities")
def capabilities(request: Request):
    g = request.app.state.gateway
    return dict(
        mode=g.mode,
        oracle={"pair_budget": 4, "neural_enabled": False},
        mirror={"controlled": True, "live_stream": False},
        intelligence={"supervisor": "LangGraph", "offline": True, "events": "ordered"},
        uploads=g.mode == "LOCAL_DEMO" and getattr(request.state, "workspace_owner", None) != "guest",
        datasets=list(g.samples),
        limits=LIMIT,
    )


@router.get(
    "/register/sample.csv",
    response_class=FileResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
def sample_csv():
    return FileResponse(
        Path(__file__).resolve().parents[2] / "datasets/samples/coop_banks_demo.csv",
        media_type="text/csv",
        filename="SYNTHETIC-coop-banks.csv",
    )


@router.post("/sessions", response_model=Issued)
def session(
    request: Request, dataset_id: str = "register-v1", payload: Input | None = None
):
    g = request.app.state.gateway
    token = g.issue(dataset_id)
    accounts = getattr(request.app.state, "accounts", None)
    if accounts:
        accounts.bind(token, request.state.workspace_owner)
    return dict(access_token=token, expires_in=900, dataset_id=dataset_id)


@router.delete("/sessions/current", status_code=204)
def revoke(request: Request, auth=Depends(HTTPBearer(auto_error=False))):
    request.app.state.gateway.revoke(auth.credentials if auth else None)
    return Response(status_code=204)


def caller(request: Request, auth=Depends(HTTPBearer(auto_error=False))):
    def run(tool, args=None, body=b"", replay=None):
        return request.app.state.gateway.execute(
            auth.credentials if auth else None,
            tool,
            args or {},
            body,
            request.state.id,
            replay,
        )

    return run


@router.post(
    "/register/upload",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "text/csv": {"schema": {"type": "string"}},
                "application/json": {
                    "schema": {"type": "array", "items": {"type": "object"}}
                },
            },
        }
    },
)
async def upload(request: Request, run=Depends(caller)) -> Result:
    return await run_in_threadpool(
        run,
        "upload",
        dict(id=request.headers.get("content-type", "missing").split(";")[0]),
        await request.body(),
    )


def read(tool):
    def endpoint(run=Depends(caller)) -> Result:
        return run(tool)

    endpoint.__name__ = tool
    return endpoint


for path, tool in [
    ("/graph", "graph"),
    ("/risk/summary", "get_graph_summary"),
    ("/risk/spof", "find_single_points_of_failure"),
    ("/risk/common-mode", "detect_common_mode_failure"),
    ("/risk/concentration", "calculate_concentration"),
]:
    router.get(path)(read(tool))


@router.post("/risk/minimal-failure-sets")
def minimal(payload: Lookup, run=Depends(caller)) -> Result:
    return run("minimal", payload.model_dump())


Replay = Annotated[
    str | None, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9._-]{1,96}$")
]


@router.post("/simulate/kill")
def simulate(payload: Failure, key: Replay = None, run=Depends(caller)) -> Result:
    return run("simulate_dependency_failure", payload.model_dump(), replay=key)


@router.post("/simulate/mitigate")
def mitigate(payload: Backup, key: Replay = None, run=Depends(caller)) -> Result:
    return run("compare_mitigation", payload.model_dump(), replay=key)


@router.get("/simulations/{simulation_id}")
def simulation(simulation_id: str, run=Depends(caller)) -> Result:
    return run("simulation", dict(id=simulation_id))


@router.get("/evidence/{evidence_id}")
def evidence(evidence_id: str, run=Depends(caller)) -> Result:
    return run("retrieve_evidence", dict(id=evidence_id))


@router.get("/scenarios", response_model=list[Scenario])
def scenarios():
    return [
        dict(
            id=k,
            dataset_id=d,
            target=t,
            classification="SYNTHETIC",
            limits=LIMIT.model_dump(),
            assumptions="Declared dependencies only. READY is hypothetical.",
        )
        for k, (d, t) in SCENARIOS.items()
    ]


@router.post("/scenarios/{scenario_id}/run")
def scenario(
    scenario_id: str,
    payload: Input | None = None,
    key: Replay = None,
    run=Depends(caller),
) -> Result:
    require(scenario_id in SCENARIOS, 404)
    dataset, target = SCENARIOS[scenario_id]
    graph = run("graph")
    require(graph.dataset_id == dataset, 409)
    args = dict(failed_dependency_ids=[target], snapshot_hash=graph.snapshot_hash)
    if scenario_id == "independent_backup_mitigation":
        return run(
            "compare_mitigation",
            dict(
                **args,
                service_instance_id="service:demo:upi",
                provider_id="vendor:independent",
                readiness="READY",
            ),
            replay=key,
        )
    return run("simulate_dependency_failure", args, replay=key)


@router.get("/report", responses={200: {"content": {"text/html": {}}}})
def report(
    simulation_id: str, format: Literal["json", "html"] = "json", run=Depends(caller)
):
    result = run("report", dict(id=simulation_id))
    concentration = run("calculate_concentration")
    require(result.snapshot_hash == concentration.snapshot_hash, 409)
    graph = run("graph")
    require(result.snapshot_hash == graph.snapshot_hash, 409)
    data = dict(
        labels={n["node_id"]: n["label"] for n in graph.findings["nodes"]},
        result=result.model_dump(),
        concentration=concentration.findings,
        regulatory=RBI,
    )
    if format == "json":
        return data
    require(format == "html")
    comparisons = result.findings.get("comparisons", [])
    before = comparisons[0]["baseline"] if comparisons else result.findings
    after = comparisons[0]["modified"] if comparisons else before

    def summary(item):
        return (
            f"{len(item['affected_institution_ids'])} institutions affected, "
            f"{len(item['unavailable_service_instance_ids'])} services unavailable, "
            f"{len(item['indeterminate_service_instance_ids'])} indeterminate. "
            f"Weighted impact {item['criticality_weighted_impact']}."
        )

    return HTMLResponse(
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<meta name=\"color-scheme\" content=\"light\">"
        "<title>NEXUS Resilience Review</title></head><body>"
        f"<h1>{html.escape(result.classification)} | Resilience review</h1>"
        f"<p>{html.escape(summary(before))}</p>"
        + (
            f"<h2>With hypothetical backup</h2><p>{html.escape(summary(after))}</p>"
            if comparisons
            else ""
        )
        + "<p>Review unresolved dependencies and test failover before relying on a backup.</p>"
        + "<details><summary>Evidence and assumptions</summary><pre>"
        + html.escape(json.dumps(data, indent=2))
        + "</pre></details></body></html>",
        headers={
            "Content-Security-Policy": "default-src 'none'",
            "X-Content-Type-Options": "nosniff",
        },
    )
