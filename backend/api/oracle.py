"""Read-only research metadata and fixed-budget, non-neural public search."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request as HttpRequest
from pydantic import BaseModel, ConfigDict

from ai_engine.aegis import Budget, Gate
from ai_engine.cortex import Request
from ai_engine.oracle.ranking import rank
from ai_engine.oracle.registry import ROOT, benchmark, card
from backend.services.gateway import require

from .cortex import Report, context, run

router = APIRouter(prefix="/oracle", tags=["Oracle"])


class Fixed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Ranking(BaseModel):
    strategy: str
    model_version: str | None
    snapshot_hash: str
    universe: int
    simulation_budget: int
    selected: list[tuple[str, str]]


def authorized(ctx: Annotated[tuple, Depends(context)]):
    require("oracle:rank" in ctx[1].permissions, 403)
    return ctx


Scope = Annotated[tuple, Depends(authorized)]


@router.get("/status")
def status(ctx: Scope):
    return {
        "status": "EXPERIMENTAL",
        "neural_enabled": False,
        "default": "HEURISTIC_RANKING",
    }


@router.get("/model-card")
def model_card(ctx: Scope):
    info = card()
    rows = json.loads((ROOT / "manifest.json").read_bytes())["graphs"]
    checkpoint = ROOT / (info["selected"] + ".safetensors")
    return {
        **info,
        "checkpoint_present": checkpoint.is_file() and not checkpoint.is_symlink(),
        "dataset": {"graphs": len(rows), "pairs": sum(row["pairs"] for row in rows)},
    }


@router.get("/benchmarks")
def results(ctx: Scope):
    return benchmark()


@router.post("/rank", response_model=Ranking)
def priority(ctx: Scope, payload: Fixed | None = None):
    gateway, session, token = ctx
    return rank(Gate(gateway, token, session, Budget()))


@router.post("/investigate", response_model=Report)
def investigation(http_request: HttpRequest, ctx: Scope, payload: Fixed | None = None):
    return run(
        http_request,
        Request(
            question="Find consequential combinations of dependency failures within a fixed investigation budget."
        ),
        ctx,
    )
