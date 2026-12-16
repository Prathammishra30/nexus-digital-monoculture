import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.services.gateway import Gateway

P = "/api/v1/oracle/"


@pytest.fixture
def client(monkeypatch):
    gateway = Gateway("PUBLIC_DEMO")
    monkeypatch.setitem(app.state._state, "gateway", gateway)
    c = TestClient(app)
    token = gateway.issue()
    c.headers["Authorization"] = "Bearer " + token
    return c, gateway, token


def test_scoping(client):
    c, g, t = client
    assert TestClient(app).get(P + "status").status_code == 401
    for action in ("rank", "investigate"):
        assert (
            c.post(
                P + action,
                json={"checkpoint": "external", "budget": 999, "dataset": "other"},
            ).status_code
            == 422
        )
    c.headers["Authorization"] = "Bearer " + g.issue(
        parent=t, scopes=["investigation:read", "dataset:read"]
    )
    assert c.post(P + "rank").status_code == 403
    assert c.post(P + "investigate").status_code == 403


def test_api(client):
    c, g, t = client
    assert not c.get(P + "status").json()["neural_enabled"]
    assert c.get(P + "model-card").json()["selected"] == "gfsrt-73"
    assert not c.get(P + "benchmarks").json()["eligible"]
    plan = c.post(P + "rank").raise_for_status().json()
    report = c.post(P + "investigate", json={}).raise_for_status().json()
    x = report["findings"]["oracle"]
    assert x["strategy"] == "HEURISTIC_RANKING" and x["selected"] == plan["selected"]
    assert x["evaluated"] == 4 and x["unexplored"] == 101 and not x["complete"]
    assert len(report["claims"]) == 20 and x["best"]["indeterminate"] > 0
    assert g.sessions[t].graph.snapshot_hash == report["snapshot_hash"]
    path = "/api/v1/mirror/traces/" + report["investigation_id"]
    assert any(
        e.get("operation") == "pair_verification" for e in c.get(path).json()["events"]
    )
    c.headers["Authorization"] = "Bearer " + g.issue()
    assert c.get(path).status_code == 404


def test_control(client):
    c, g, t = client
    r = (
        c.post("/api/v1/mirror/experiments/mirror_oracle_unavailable/run")
        .raise_for_status()
        .json()
    )
    assert r["comparison"]["fallback"] and r["comparison"]["equal"]
    assert not g.sessions[t].runs
    assert c.get("/api/v1/mirror/resilience").status_code == 200
    assert any(e.get("operation") == "fallback" for e in r["fault"]["events"])
