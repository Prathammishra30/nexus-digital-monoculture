"""Explicit local experiment. No server model switch."""

import torch

from ai_engine.aegis import Budget, Gate
from ai_engine.oracle.ranking import search
from backend.services.gateway import Gateway


def demo():
    torch.set_num_threads(2)
    gateway = Gateway("LOCAL_DEMO")
    token = gateway.issue()
    for options in ({"research": True}, {"unavailable": True}, {}):
        gate = Gate(gateway, token, gateway.sessions[token], Budget())
        plan, claims = search(gate, **options)
        print(
            plan["strategy"],
            plan["model_version"],
            plan["universe"],
            plan["evaluated"],
            plan["best"],
            len(claims),
        )
        print(
            [
                (e["operation"], round(e["latency_ms"], 2))
                for e in gate.events
                if "operation" in e
            ]
        )
        if options.get("research"):
            assert plan["strategy"] == "ORACLE_NEURAL"


if __name__ == "__main__":
    demo()
