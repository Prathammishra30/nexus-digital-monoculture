import time
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from ai_engine.experiments import FAULTS, execute
from ai_engine.mirror import (
    CONTROL,
    LIVE,
    capabilities,
    graph,
    metrics,
    providers,
    resilience,
    topology,
)
from backend.services.gateway import require

from .cortex import context

CASES={**FAULTS,"mirror_oracle_unavailable":"ranking_artifact"}
router = APIRouter(prefix="/mirror", tags=["Mirror"])
slots = BoundedSemaphore(1)


class Experiment(BaseModel):
    run_id: str
    classification: str
    experiment_id: str
    baseline: dict
    fault: dict
    comparison: dict
    assumptions: str
    duration_ms: float


def reader(ctx: Annotated[tuple, Depends(context)]):
    require("mirror:read" in ctx[1].permissions, 403)
    return ctx


Scope = Annotated[tuple, Depends(reader)]


@router.get("/dependencies")
def dependencies(ctx: Scope):
    with ctx[1].lock:
        return topology(graph(*ctx[:2]))


@router.get("/capabilities")
def available(ctx: Scope):
    with ctx[1].lock:
        return capabilities(graph(*ctx[:2]))


@router.get("/providers")
def health(ctx: Scope):
    with ctx[1].lock:
        return providers(*ctx[:2])


@router.get("/metrics")
def counters(ctx: Scope):
    with ctx[1].lock:
        return metrics(ctx[1])


@router.get("/resilience")
def analysis(ctx: Scope):
    return resilience(*ctx[:2])


@router.get("/experiments")
def catalog(ctx: Scope):
    return {
        "classification": CONTROL,
        "dataset_id": "register-v1",
        "experiments": CASES,
    }


@router.post("/experiments/{experiment_id}/run", response_model=Experiment)
async def trial(experiment_id: str, request: Request, ctx: Scope):
    from starlette.concurrency import run_in_threadpool

    require(not request.query_params and (await request.body()).strip() in (b"", b"{}"))
    require(experiment_id in CASES, 404)
    return await run_in_threadpool(launch, ctx, experiment_id)


def launch(ctx, name):
    gateway, session, token = ctx
    require("mirror:experiment" in session.permissions, 403)
    require(slots.acquire(blocking=False), 429)
    try:
        with session.lock:
            now = time.monotonic()
            while session.trials and session.trials[0] < now - 60:
                session.trials.popleft()
            require(len(session.trials) < 4, 429)
            session.trials.append(now)
            data = execute(gateway, token, session, name)
            require(session.expires > time.monotonic(), 401)
            if len(session.experiments) >= 3:
                session.experiments.pop(next(iter(session.experiments)))
            session.experiments[data["run_id"]] = data
            return data
    finally:
        slots.release()


@router.get("/experiments/runs/{run_id}", response_model=Experiment)
def result(run_id: str, ctx: Scope):
    with ctx[1].lock:
        data = ctx[1].experiments.get(run_id)
        require(data, 404)
        return data


@router.get("/traces/{trace_id}")
def trace(trace_id: str, ctx: Scope):
    s = ctx[1]
    with s.lock:
        records = [(LIVE, r) for r in s.investigations.values()]
        records.extend(
            (CONTROL, x[k])
            for x in s.experiments.values()
            for k in ("baseline", "fault")
        )
        for label, r in records:
            if r["investigation_id"] == trace_id:
                return {
                    "classification": label,
                    "replay": True,
                    "telemetry": r["telemetry"],
                    "events": r["events"],
                }
        require(False, 404)
