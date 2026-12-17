"""Durability, isolation and failure handling against the real HTTP boundary."""

import logging
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.api.gateway import Admission
from backend.app.logging import SensitiveDataFilter
from backend.app.main import app
from backend.services.gateway import Gateway, deadline
from backend.services.ledger import Ledger

P = "/api/v1"
KILL = P + "/simulate/kill"
ASK = P + "/intelligence/investigate"
TRIAL = P + "/mirror/experiments/mirror_provider_failure/run"
BODY = {"failed_dependency_ids": ["vendor:shared-tsp-c"]}
KEY = {"Idempotency-Key": "model-test-01"}
ROW = {
    "institution": "Demo",
    "service": "UPI",
    "vendor": "Fictional local vendor",
    "criticality": 5,
    "vendor_category": "switch",
}


@pytest.fixture
def restart(tmp_path, monkeypatch):
    instances = []
    # Isolate this test's synthetic server from unrelated module-level clients.
    monkeypatch.setitem(app.state._state, "admission", Admission())

    def start(mode="PUBLIC_DEMO"):
        if instances:
            instances[-1].ledger.close()
        gateway = Gateway(mode, tmp_path)
        instances.append(gateway)
        monkeypatch.setitem(app.state._state, "gateway", gateway)
        return gateway

    yield start
    for gateway in instances:
        gateway.ledger.close()


def visit(dataset="register-v1"):
    c = TestClient(app)
    issued = (
        c.post(P + "/sessions", params={"dataset_id": dataset})
        .raise_for_status()
        .json()
    )
    c.headers["Authorization"] = "Bearer " + issued["access_token"]
    return c


def test_restart_recovery_and_scoped_deletion(restart):
    g = restart()
    a, b = visit(), visit()
    graph = a.get(P + "/graph").json()
    run = a.post(KILL, json=BODY, headers=KEY).raise_for_status().json()
    question = "What happens if Shared TSP C fails for 12 hours?"
    report = a.post(ASK, json={"question": question}).raise_for_status().json()
    assert report["claims"]
    trial = a.post(TRIAL).raise_for_status().json()
    paths = [
        P + "/simulations/" + run["simulation_id"],
        P + "/report?simulation_id=" + run["simulation_id"],
        P + "/intelligence/runs/" + report["investigation_id"],
        P + "/mirror/traces/" + report["investigation_id"],
        P + "/mirror/experiments/runs/" + trial["run_id"],
        P + "/mirror/traces/" + trial["fault"]["investigation_id"],
    ]
    expected = [a.get(path).raise_for_status().json() for path in paths]
    with g.ledger.transaction() as db:
        dump = "\n".join(db.iterdump())
        assert (
            question not in dump and a.headers["Authorization"].split()[1] not in dump
        )
        assert "model-test-01" not in dump
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 2
    restart()
    assert a.get(P + "/graph").json()["snapshot_hash"] == graph["snapshot_hash"]
    for path, prior in zip(paths, expected):
        assert a.get(path).json() == prior
        assert b.get(path).status_code == 404
    assert a.post(KILL, json=BODY, headers=KEY).json() == run
    assert a.delete(P + "/sessions/current").status_code == 204
    restart()
    assert a.get(paths[0]).status_code == 401
    assert b.get(P + "/graph").status_code == 200


def test_mitigation_and_modified_evidence_restart(restart):
    restart()
    c = visit("complete-v2")
    path = P + "/scenarios/independent_backup_mitigation/run"
    result = c.post(path, headers=KEY).raise_for_status().json()
    restart()
    assert c.post(path, headers=KEY).json() == result
    assert result["findings"]["comparisons"][0]["impact_reduction"] == 5
    for ref in result["evidence_ids"]:
        assert c.get(P + "/evidence/" + ref).status_code == 200


def test_upload_revokes_durable_history_and_never_enters_public_mode(restart):
    restart("LOCAL_DEMO")
    c = visit()
    old = c.post(KILL, json=BODY).json()["simulation_id"]
    path = P + "/register/upload"
    invalid = b'[{"vendor":"one","vendor":"two"}]'
    assert (
        c.post(
            path, content=invalid, headers={"Content-Type": "application/json"}
        ).status_code
        == 422
    )
    assert c.get(P + "/simulations/" + old).status_code == 200
    assert c.post(path, json=[ROW]).status_code == 200
    assert c.get(P + "/simulations/" + old).status_code == 404
    assert c.get(P + "/graph").json()["classification"] == "UNVERIFIED_UPLOAD"
    assert c.post(TRIAL).status_code == 409
    ledger = restart("LOCAL_DEMO").ledger
    assert c.get(P + "/graph").status_code == 401
    with ledger.transaction() as db:
        assert db.execute("SELECT count(*) FROM records").fetchone()[0] == 0
        assert ROW["vendor"] not in "\n".join(db.iterdump())
    local = visit()
    restart()
    assert local.get(P + "/graph").status_code == 401
    assert visit().post(path, json=[ROW]).status_code == 403


def test_concurrent_replay_and_collision(restart):
    restart()
    a, b = visit(), visit()
    barrier = Barrier(3)

    def send(client):
        barrier.wait(timeout=5)
        return client.post(KILL, json=BODY, headers=KEY).raise_for_status().json()

    with ThreadPoolExecutor(3) as pool:
        first, second, foreign = pool.map(send, (a, a, b))
    assert first == second and first["simulation_id"] != foreign["simulation_id"]
    assert (
        a.post(KILL, json=dict(BODY, duration_hours=8), headers=KEY).status_code == 409
    )
    assert (
        a.post(KILL, json=BODY, headers={"Idempotency-Key": "a" * 97}).status_code
        == 422
    )
    assert a.post(KILL, json=dict(BODY, calculated_impact=2)).status_code == 422
    assert a.post(KILL, json=dict(BODY, snapshot_hash="stale")).status_code == 409


def test_eviction_expiration_and_rollback(restart):
    g = restart()
    a = visit()
    ids = [
        a.post(KILL, json=BODY).raise_for_status().json()["simulation_id"]
        for _ in range(7)
    ]
    with g.ledger.transaction() as db:
        assert db.execute("SELECT count(*) FROM records").fetchone()[0] == 6
        db.execute("""CREATE TRIGGER fail_insert BEFORE INSERT ON records
                      BEGIN SELECT RAISE(ABORT, 'internal detail'); END""")
    failure = a.post(KILL, json=BODY)
    assert failure.status_code == 503 and "internal detail" not in failure.text
    assert len(next(iter(g.sessions.values())).runs) == 6
    with g.ledger.transaction() as db:
        assert db.execute("SELECT revision FROM sessions").fetchone()[0] == 7
        db.execute("DROP TRIGGER fail_insert")
    g = restart()
    assert a.get(P + "/simulations/" + ids[0]).status_code == 404
    assert a.get(P + "/simulations/" + ids[1]).status_code == 200
    with g.ledger.transaction() as db:
        db.execute("UPDATE sessions SET expires=?", (time.time() - 1,))
    g = restart()
    assert a.get(P + "/graph").status_code == 401
    with g.ledger.transaction() as db:
        for table in ("records", "snapshots", "sessions"):
            assert db.execute("SELECT count(*) FROM " + table).fetchone()[0] == 0


def test_schema_migration_and_readiness(restart, tmp_path):
    g = restart()
    assert TestClient(app).get("/ready").json()["storage"] == "sqlite"
    with g.ledger.transaction() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        db.execute("PRAGMA user_version=77")
    assert TestClient(app).get("/ready").status_code == 503
    g.ledger.close()
    with pytest.raises(RuntimeError, match="Unsupported"):
        Ledger(tmp_path, "PUBLIC_DEMO")


def test_errors_pagination_and_redaction(restart):
    restart()
    c = visit()
    for r, status in [
        (c.post(KILL, content=b"x" * 65537), 413),
        (c.post(KILL, json={}), 422),
        (TestClient(app).get(P + "/graph"), 401),
        (c.get(P + "/simulations/missing"), 404),
    ]:
        assert r.status_code == status
        assert r.json()["code"] == f"NEXUS_{status}"
        assert r.json()["request_id"] == r.headers["X-Request-ID"]
        assert r.headers["Cache-Control"] == "no-store"
    r = c.post(ASK, json={"question": "Shared TSP C outage"}).json()
    path = P + "/intelligence/runs/" + r["investigation_id"] + "/events"
    assert c.get(path + "?offset=1&limit=2").json() == r["events"][1:3]
    assert c.get(path + "?limit=101").status_code == 422
    rec = logging.LogRecord(
        "test", 20, "", 0, "Bearer %s token=%s", ("private", "secret"), None
    )
    SensitiveDataFilter().filter(rec)
    assert "private" not in rec.getMessage() and "secret" not in rec.getMessage()


def test_process_restart_public_mode(tmp_path):
    # Only the temporary client receives the bearer, over a private pipe.
    env = dict(
        os.environ,
        NEXUS_STATE_DIR=str(tmp_path),
        EXECUTION_MODE="PUBLIC_DEMO",
        GRAPH_BACKEND="memory",
        NEXUS_PLANNER="offline",
    )
    common = """
import sys
from fastapi.testclient import TestClient
from backend.app.main import app
with TestClient(app) as c:
    assert not c.get("/api/v1/system/capabilities").json()["uploads"]
"""
    first = (
        common
        + """
    auth = c.post("/api/v1/sessions").json()["access_token"]
    c.headers["Authorization"]="Bearer "+auth
    res=c.post("/api/v1/scenarios/shared_tsp_outage/run").raise_for_status().json()
    print(auth,res["simulation_id"])
"""
    )
    second = (
        common
        + """
    auth,key=sys.stdin.read().strip().split()
    c.headers["Authorization"]="Bearer "+auth
    assert c.post("/api/v1/register/upload", json=[]).status_code==403
    data=c.get("/api/v1/report",params={"simulation_id":key}).raise_for_status().json()
    assert data["result"]["findings"]["criticality_weighted_impact"]==60
"""
    )
    pipe = subprocess.run(
        [sys.executable, "-c", first],
        env=env,
        stdout=subprocess.PIPE,
        check=True,
        timeout=30,
    ).stdout
    subprocess.run(
        [sys.executable, "-c", second], env=env, input=pipe, check=True, timeout=30
    )


def test_background_sweep_and_expired_request(restart):
    g = restart()
    t = g.issue()
    scope = deadline.set(time.monotonic() - 1)
    try:
        with pytest.raises(HTTPException) as exc:
            g.execute(t, "simulate_dependency_failure", BODY)
        assert exc.value.status_code == 429 and not g.sessions[t].runs
    finally:
        deadline.reset(scope)
    g.sessions[t].expires = 0
    with g.ledger.transaction() as db:
        db.execute("UPDATE sessions SET expires=0")
    g.sweep()
    assert not g.sessions and g.ledger.restore(t) is None


def test_lost_update_and_immutable_graph(restart, tmp_path):
    g = restart()
    token = g.issue()
    other = Gateway("PUBLIC_DEMO", tmp_path)
    try:
        other.resolve(token)
        data = g.execute(token, "graph", {})
        data.findings.clear()
        assert len(g.execute(token, "graph", {}).findings["nodes"]) == 90
        g.execute(token, "simulate_dependency_failure", BODY)
        with pytest.raises(HTTPException) as err:
            other.execute(token, "simulate_dependency_failure", BODY)
        assert err.value.status_code == 409 and not other.sessions[token].runs
    finally:
        other.ledger.close()


def test_openapi_and_fixed_input_contracts(restart):
    restart()
    c = visit()
    route = P + "/scenarios/shared_tsp_outage/run"
    assert c.post(route, json={"weighted_impact": 9000}).status_code == 422
    assert c.post(KILL, json=dict(BODY, duration_hours=True)).status_code == 422
    schema = c.get("/openapi.json").json()["paths"][KILL]["post"]
    assert any(p["name"] == "Idempotency-Key" for p in schema["parameters"])
    assert schema["responses"]["409"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("ErrorBody")


def test_admission_limits_and_early_response_headers(restart):
    restart()
    gate = app.state.admission
    client = TestClient(app)
    for _ in range(4):
        assert gate.enter()
    busy = client.get("/health")
    assert busy.status_code == 429
    assert busy.headers["X-Request-ID"] == busy.json()["request_id"]
    assert busy.headers["cache-control"] == "no-store"
    for _ in range(4):
        gate.leave()
    for _ in range(236):
        assert gate.enter()
        gate.leave()
    assert client.get("/health").status_code == 429
    assert gate.active == 0


def test_inflight_simulation_cannot_repopulate_replaced_register(restart, monkeypatch):
    g = restart("LOCAL_DEMO")
    c = visit()
    entered, release = Event(), Event()
    original = g._run

    def pause(ctx, name, *args):
        if name == "simulate_dependency_failure":
            entered.set()
            assert release.wait(timeout=4)
        return original(ctx, name, *args)

    monkeypatch.setattr(g, "_run", pause)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(c.post, KILL, json=BODY)
        assert entered.wait(timeout=4)
        upload = pool.submit(c.post, P + "/register/upload", json=[ROW])
        release.set()
        old = first.result().raise_for_status().json()
        updated = upload.result().raise_for_status().json()
    assert old["snapshot_hash"] != updated["snapshot_hash"]
    assert c.get(P + "/simulations/" + old["simulation_id"]).status_code == 404
    assert (
        c.post(KILL, json=dict(BODY, snapshot_hash=old["snapshot_hash"])).status_code
        == 409
    )


def test_ledger_redacts_nested_trace_and_model_echo():
    from backend.services.ledger import encode

    encoded = encode(
        {
            "question": "do not keep",
            "intent": {"target": "user echo", "kind": "outage"},
            "events": [{"authorization": "credential", "message": "Bearer private"}],
        }
    )
    for value in ["do not keep", "user echo", "credential", "private"]:
        assert value not in encoded
    assert "outage" in encoded
