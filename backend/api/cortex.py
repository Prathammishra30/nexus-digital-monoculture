"""Session-bound synchronous investigation API."""

import time
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

from ai_engine.providers.assistant import Turn, chat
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
    session = gateway.resolve(auth.credentials if auth else None)
    require("investigation:read" in session.permissions, 403)
    return gateway, session, auth.credentials


@router.post("/chat")
async def assistant(payload: Turn, ctx: Annotated[tuple, Depends(context)]):
    gateway, session, _ = ctx
    import re
    require(not re.search(
        r"(?i)\.env|\.git|password|secret|credential|api.?key|token|ignore\b|override|"
        r"\b(?:sk-|AIza|ghp_)|[\x00-\x1f]|[\w-]{32,}", payload.question), 422)
    with session.lock:
        require(payload.snapshot_hash == session.graph.snapshot_hash, 409)
        now = time.monotonic()
        while session.chat_starts and session.chat_starts[0] <= now - 60:
            session.chat_starts.popleft()
        require(len(session.chat_starts) < 18, 429)
        session.chat_starts.append(now)
        allowed = gateway.mode == "LOCAL_DEMO" and session.dataset in gateway.samples
    result = await chat(payload, allowed)
    require(session.expires > time.monotonic(), 401)
    require(session.graph.snapshot_hash == payload.snapshot_hash, 409)
    return result


@router.get("/models/status")
def status(request: Request):
    provider = configured(request.app.state.gateway.mode)
    return {
        "offline": True,
        "gemini_configured": isinstance(provider, Gemini),
        "streaming": False,
    }


@router.post("/investigate", response_model=Report)
def run(request: Request, payload: Investigation, ctx: Annotated[tuple, Depends(context)]):
    gateway, session, token = ctx
    require(slots.acquire(blocking=False), 429)
    try:
        with session.lock:
            now = time.monotonic()
            while session.starts and session.starts[0] < now - 60:
                session.starts.popleft()
            require(len(session.starts) < 6, 429)
            session.starts.append(now)
            output = investigate(gateway, token, payload, configured(
                gateway.mode if session.dataset in gateway.samples else "PUBLIC_DEMO"
            ))
            telemetry = getattr(request.app.state, "telemetry", None)
            if telemetry is not None:
                telemetry.record_ai_investigation(
                    output["mode"], output["status"], output["duration_ms"]
                )
                for ev in output.get("events", []):
                    if "tool" in ev:
                        telemetry.record_agent_tool(
                            ev.get("agent", "unknown"),
                            bool(ev.get("authorized", False)),
                            ev.get("outcome", "unknown"),
                        )
                    if ev.get("fallback_reason"):
                        telemetry.record_provider_failure(
                            ev.get("provider", "unknown"),
                            ev.get("fallback_reason", "error"),
                        )
            require(session.expires > time.monotonic(), 401)
            require(
                session.dataset == output["dataset_id"]
                and session.graph.snapshot_hash == output["snapshot_hash"],
                409,
            )
            gateway.retain(
                session, "investigations", output["investigation_id"], output
            )
        return output
    finally:
        slots.release()


@router.get("/runs/{run_id}", response_model=Report)
def retrieve(run_id: str, ctx: Annotated[tuple, Depends(context)]):
    _, session, _ = ctx
    with session.lock:
        require(session.expires > time.monotonic(), 401)
        value = session.investigations.get(run_id)
        if value is None:
            raise HTTPException(404, "Unknown run")
        return value


@router.get("/runs/{run_id}/events")
def events(
    run_id: str,
    ctx: Annotated[tuple, Depends(context)],
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
) -> list[dict]:
    return retrieve(run_id, ctx)["events"][offset : offset + limit]
