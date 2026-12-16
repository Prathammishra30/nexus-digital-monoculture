"""Session-bound synchronous investigation API."""

import time
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

from ai_engine.cortex import Budget, Claim, investigate
from ai_engine.cortex import Request as Investigation
from ai_engine.providers.investigation import Gemini, configured
from backend.services.gateway import require


class Report(BaseModel):
    model_config = ConfigDict(extra="allow")
    investigation_id: str
    dataset_id: str
    snapshot_hash: str
    classification: str
    budget: Budget
    mode: str
    status: str
    summary: str
    claims: list[Claim]
    evidence_ids: list[str]
    comparisons: list[dict]
    challenger: list[dict]
    regulatory: list[dict]
    limitations: list[str]
    rejected: list[dict]
    events: list[dict]


router = APIRouter(prefix="/intelligence", tags=["Cortex"])
slots = BoundedSemaphore(2)


def context(
    request: Request,
    auth: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
):
    gateway = request.app.state.gateway
    session = gateway.sessions.get(auth.credentials if auth else None)
    require(session and session.expires > time.monotonic(), 401)
    require("investigation:read" in session.permissions, 403)
    return gateway, session, auth.credentials


@router.get("/models/status")
def status(request: Request):
    provider = configured(request.app.state.gateway.mode)
    return {
        "offline": True,
        "gemini_configured": isinstance(provider, Gemini),
        "streaming": False,
    }


@router.post("/investigate", response_model=Report)
def run(payload: Investigation, ctx: Annotated[tuple, Depends(context)]):
    gateway, session, token = ctx
    require(slots.acquire(blocking=False), 429)
    try:
        with session.lock:
            now = time.monotonic()
            while session.starts and session.starts[0] < now - 60:
                session.starts.popleft()
            require(len(session.starts) < 6, 429)
            session.starts.append(now)
        output = investigate(gateway, token, payload, configured(gateway.mode))
        with session.lock:
            require(session.expires > time.monotonic(), 401)
            require(
                session.dataset == output["dataset_id"]
                and session.graph.snapshot_hash == output["snapshot_hash"],
                409,
            )
            if len(session.investigations) >= 4:
                session.investigations.pop(next(iter(session.investigations)))
            session.investigations[output["investigation_id"]] = output
        return output
    finally:
        slots.release()


@router.get("/runs/{run_id}", response_model=Report)
def retrieve(run_id: str, ctx: Annotated[tuple, Depends(context)]):
    _, session, _ = ctx
    with session.lock:
        value = session.investigations.get(run_id)
        if value is None:
            raise HTTPException(404, "Unknown run")
        return value


@router.get("/runs/{run_id}/events")
def events(run_id: str, ctx: Annotated[tuple, Depends(context)]):
    return retrieve(run_id, ctx)["events"]
