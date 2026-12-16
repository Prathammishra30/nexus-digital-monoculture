"""Predefined, isolated synthetic adapter trials."""

from time import perf_counter
from uuid import uuid4

from backend.services.gateway import require

from .aegis import verify_pair
from .cortex import Budget, Request, investigate
from .mirror import CONTROL, capabilities, graph


class RateLimited(Exception):
    pass


class VerificationUnavailable(Exception):
    pass


FAULTS = {
    "mirror_provider_failure": "timeout",
    "mirror_verifier_failure": "verification",
    "mirror_telemetry_failure": "telemetry",
    "provider_auth": "auth",
    "provider_rate_limit": "rate",
    "provider_unavailable": "temporary",
    "provider_malformed": "malformed",
    "unauthorized_tool": "tool",
    "fabricated_claim": "claim",
}


class Controlled:
    def __init__(self, fault):
        self.fault = fault

    def plan(self, question):
        exceptions = {
            "timeout": TimeoutError,
            "auth": PermissionError,
            "rate": RateLimited,
            "temporary": ConnectionError,
        }
        if self.fault in exceptions:
            raise exceptions[self.fault]()
        return {
            "malformed": {"kind": "invalid"},
            "tool": {"tool": "upload"},
            "claim": {"claim": {"metric": "affected_institution_ids", "value": 999}},
        }.get(self.fault, {"kind": "outage"})


def broken_sink(event):
    raise OSError


def unavailable(*args):
    raise VerificationUnavailable


def execute(gateway, token, session, experiment):
    oracle = experiment == "mirror_oracle_unavailable"
    require(experiment in FAULTS or oracle, 404)
    require(
        "mirror:experiment" in session.permissions
        and gateway.sessions.get(token) is session,
        403,
    )
    require(session.dataset == "register-v1", 409)
    start = perf_counter()
    child = gateway.issue(
        parent=token,
        scopes=[
            "dataset:read",
            "simulation:execute",
            "investigation:read",
            "evidence:read",
        ]
        + (["oracle:rank"] if oracle else []),
    )
    try:
        scope = gateway.sessions[child]
        require(scope.dataset == "register-v1", 409)

        if oracle:
            from .oracle.ranking import controlled

            return controlled(gateway, child, start)

        def run(fault):
            r = investigate(
                gateway,
                child,
                Request(question="Shared TSP C outage"),
                Controlled(fault),
                Budget(seconds=3),
                collector=broken_sink if fault == "telemetry" else None,
                verifier=unavailable if fault == "verification" else None,
            )
            r["classification_source"] = CONTROL
            return r

        baseline = run(None)
        fault = FAULTS[experiment]
        trial = run(fault)
        comparison = verify_pair(scope, baseline, trial)
        g = graph(gateway, scope)
        before = capabilities(g, external="AVAILABLE")
        failed = {"verification": "aegis", "telemetry": "collector"}.get(
            fault, "gemini"
        )
        after = capabilities(g, {failed}, external="AVAILABLE")
        if failed == "gemini" and trial["mode"] == "FALLBACK_DETERMINISTIC":
            after["language"] = "DEGRADED"
        comparison.update(
            fallback=trial["mode"] == "FALLBACK_DETERMINISTIC",
            observed_verification=bool(trial["claims"]),
            telemetry=trial["telemetry"],
            modeled_before=before,
            modeled_after=after,
            preserved=[k for k in before if before[k] == after[k]],
            impacted=[k for k in before if before[k] != after[k]],
        )
        return {
            "run_id": uuid4().hex,
            "classification": CONTROL,
            "experiment_id": experiment,
            "baseline": baseline,
            "fault": trial,
            "comparison": comparison,
            "duration_ms": (perf_counter() - start) * 1000,
            "assumptions": "SYNTHETIC test adapter. Modeled capabilities assume a working planner before the fault. No live provider reliability or language equivalence established.",
        }
    finally:
        with gateway.lock:
            gateway.sessions.pop(child, None)
