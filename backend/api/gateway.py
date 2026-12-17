import asyncio
from starlette.concurrency import run_in_threadpool
import csv
import html
import json
import time
from collections import deque
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBearer
from fastapi.exceptions import RequestValidationError
from risk_engine.counterfactual import ComputationLimitExceeded
from backend.services.gateway import (
    Gateway,
    Failure,
    Backup,
    Lookup,
    Result,
    LIMIT,
    require,
)
from backend.services.fixtures import SCENARIOS, RBI

router = APIRouter()


def install(app, mode):
    gateway = Gateway(mode)
    app.state.gateway = gateway
    recent = deque()
    active = 0

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid request"}, 422)

    @app.middleware("http")
    async def guard(request, call_next):
        nonlocal active
        now = time.monotonic()
        while recent and recent[0] < now - 60:
            recent.popleft()
        request.state.id = uuid4().hex
        if active >= 4 or len(recent) >= 240:
            return JSONResponse({"detail": "Busy"}, 429)
        recent.append(now)
        active += 1
        try:
            async with asyncio.timeout(10):
                chunks = bytearray()
                async for chunk in request.stream():
                    if len(chunks) + len(chunk) > 65536:
                        return JSONResponse({"detail": "Body too large"}, 413)
                    chunks.extend(chunk)
                request._body = bytes(chunks)
                response = await call_next(request)
        except ComputationLimitExceeded:
            response = JSONResponse({"detail": "Budget exhausted"}, 429)
        except (ValueError, csv.Error, RecursionError):
            response = JSONResponse({"detail": "Invalid input"}, 422)
        except TimeoutError:
            response = JSONResponse({"detail": "Budget exhausted"}, 429)
        except Exception:
            response = JSONResponse({"detail": "Execution failed"}, 500)
        finally:
            active -= 1
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Request-ID": request.state.id,
                "X-Frame-Options": "DENY",
            }
        )
        return response

    @app.get("/ready")
    def ready():
        return {"ready": bool(gateway.samples)}


@router.get("/system/capabilities")
def capabilities(request: Request):
    g = request.app.state.gateway
    return dict(
        mode=g.mode,
        oracle={"pair_budget":4,"neural_enabled":False},
        mirror={"controlled":True,"live_stream":False},
        intelligence={"supervisor": "LangGraph", "offline": True, "events": "ordered"},
        uploads=g.mode == "LOCAL_DEMO",
        datasets=list(g.samples),
        limits=LIMIT,
    )


@router.get("/register/sample.csv")
def sample_csv():
    return FileResponse(
        Path(__file__).resolve().parents[2] / "datasets/samples/coop_banks_demo.csv",
        media_type="text/csv", filename="SYNTHETIC-coop-banks.csv"
    )


@router.post("/sessions")
def session(request: Request, dataset_id: str = "register-v1"):
    g = request.app.state.gateway
    return dict(access_token=g.issue(dataset_id), expires_in=900, dataset_id=dataset_id)


def caller(request: Request, auth=Depends(HTTPBearer(auto_error=False))):
    def run(tool, args=None, body=b""):
        return request.app.state.gateway.execute(
            auth.credentials if auth else None, tool, args or {}, body, request.state.id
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


@router.post("/simulate/kill")
def simulate(payload: Failure, run=Depends(caller)) -> Result:
    return run("simulate_dependency_failure", payload.model_dump())


@router.post("/simulate/mitigate")
def mitigate(payload: Backup, run=Depends(caller)) -> Result:
    return run("compare_mitigation", payload.model_dump())


@router.get("/simulations/{simulation_id}")
def simulation(simulation_id: str, run=Depends(caller)) -> Result:
    return run("simulation", dict(id=simulation_id))


@router.get("/evidence/{evidence_id}")
def evidence(evidence_id: str, run=Depends(caller)) -> Result:
    return run("retrieve_evidence", dict(id=evidence_id))


@router.get("/scenarios")
def scenarios():
    return [
        dict(
            id=k,
            dataset_id=d,
            target=t,
            classification="SYNTHETIC",
            limits=LIMIT,
            assumptions="Declared dependencies only. READY is hypothetical.",
        )
        for k, (d, t) in SCENARIOS.items()
    ]


@router.post("/scenarios/{scenario_id}/run")
def scenario(scenario_id: str, run=Depends(caller)) -> Result:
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
        )
    return run("simulate_dependency_failure", args)


@router.get("/report")
def report(simulation_id: str, format: str = "json", run=Depends(caller)):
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
        f"<h1>{result.classification} | Resilience review</h1>"
        f"<p>{summary(before)}</p>"
        + (
            f"<h2>With hypothetical backup</h2><p>{summary(after)}</p>"
            if comparisons
            else ""
        )
        + "<p>Review unresolved dependencies and test failover before relying on a backup.</p>"
        + "<details><summary>Evidence and assumptions</summary><pre>"
        + html.escape(json.dumps(data, indent=2))
        + "</pre></details>",
        headers={"Content-Security-Policy": "default-src 'none'"},
    )
