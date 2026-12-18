"""Release boundaries. All persistence is confined to disposable fixtures."""

import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from backend.api.gateway import Admission
from backend.app.config import Settings, validate_demo
from backend.app.main import app
from backend.services.gateway import Gateway
from backend.services.ledger import Ledger


@pytest.mark.parametrize("override", [
    {"app_env": "production"}, {"app_env": "staging"},
    {"execution_mode": "PUBLIC_DEMO", "debug": True},
    {"execution_mode": "PUBLIC_DEMO", "graph_backend": "neo4j"},
    {"execution_mode": "unknown"}, {"cors_origins": ["*"]},
    {"cors_origins": ["https://trusted.invalid@untrusted.invalid"]},
    {"cors_origins": ["http://insecure.invalid"]},
])
def test_demo_startup_guard(override):
    with pytest.raises(ValueError):
        validate_demo(Settings().model_copy(update=override))


def test_peer_budget(monkeypatch):
    monkeypatch.setenv("NEXUS_PEER_RPM", "1")
    gate = Admission()
    monkeypatch.setitem(app.state._state, "admission", gate)
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    response = client.get("/ready", headers={"X-Forwarded-For": "other"})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
    assert gate.enter("different")


def test_endpoint_window():
    gate = Admission()
    for _ in range(30):
        assert gate.enter("peer", "/report")
        gate.leave()
    assert not gate.enter("peer", "/report")
    assert gate.enter("peer", "/sessions")


def test_wrong_schema_same_version(tmp_path):
    db = Ledger(tmp_path, "PUBLIC_DEMO")
    db.close()
    with closing(sqlite3.connect(db.path)) as conn:
        conn.execute("ALTER TABLE records ADD COLUMN unexpected TEXT")
    with pytest.raises(RuntimeError, match="schema"):
        Ledger(tmp_path, "PUBLIC_DEMO")


def test_private_upload_cannot_enable_provider(tmp_path, monkeypatch):
    from backend.api import cortex
    from ai_engine.providers.investigation import Offline

    modes = []
    monkeypatch.setattr(cortex, "configured", lambda mode: modes.append(mode) or Offline())
    gateway = Gateway("LOCAL_DEMO", tmp_path)
    monkeypatch.setitem(app.state._state, "gateway", gateway)
    monkeypatch.setitem(app.state._state, "admission", Admission())
    try:
        client = TestClient(app)
        client.headers["Authorization"] = "Bearer " + gateway.issue()
        row = dict(institution="Demo", service="UPI", vendor="Shared TSP C",
                   criticality=5, vendor_category="switch")
        client.post("/api/v1/register/upload", json=[row]).raise_for_status()
        result = client.post("/api/v1/intelligence/investigate",
                             json={"question": "Shared TSP C outage"})
        assert result.status_code == 200
        assert result.json()["mode"] == "OFFLINE_DETERMINISTIC"
        assert modes == ["PUBLIC_DEMO"]
    finally:
        gateway.ledger.close()


def test_audit_has_no_path_query_or_credential(monkeypatch):
    import json
    from backend.api import gateway

    messages = []
    monkeypatch.setattr(gateway.logger, "info", messages.append)
    monkeypatch.setitem(app.state._state, "admission", Admission())
    reply = TestClient(app).get("/api/v1/graph?key=private-query",
                                headers={"Authorization": "Bearer invalid-credential"})
    assert reply.status_code == 401
    assert "private-query" not in messages[-1] and "invalid-credential" not in messages[-1]
    event = json.loads(messages[-1])
    assert event["method"] == "GET" and event["error"]
    assert event["correlation_id"] == reply.headers["X-Request-ID"]

def test_audit_streams_are_distinct(monkeypatch):
    import json
    import logging
    from backend.api.gateway import audit_operation

    security, business = [], []
    for stream, sink in [("security", security), ("business", business)]:
        monkeypatch.setattr(logging.getLogger("nexus.audit." + stream), "info", sink.append)
    for status in (403, 200):
        audit_operation(dict(status=status, route="/report", method="GET",
                             timestamp="utc", correlation_id="request",
                             event="GET /report", token="must-be-omitted"))
    assert json.loads(security[0])["status"] == 403
    assert json.loads(business[0])["status"] == 200
    assert "must-be-omitted" not in str(security + business)
