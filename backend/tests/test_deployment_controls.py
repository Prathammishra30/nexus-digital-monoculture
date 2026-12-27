"""Offline deployment safeguards. No external credentials or live bank data."""

import os

import pytest
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient

from backend.api.gateway import Admission
from backend.app.main import app
from backend.security.payloads import load_data_key
from backend.services.tenant_store import TenantStore


def test_key_file_required_and_bounded(tmp_path, monkeypatch):
    monkeypatch.delenv("NEXUS_DATA_KEY_FILE", raising=False)
    with pytest.raises(RuntimeError):
        load_data_key()
    path = tmp_path / "data.key"
    monkeypatch.setenv("NEXUS_DATA_KEY_FILE", str(path))
    for n in (0, 31, 33):
        path.write_bytes(os.urandom(n))
        with pytest.raises(RuntimeError):
            load_data_key()
    key = os.urandom(32)
    path.write_bytes(key)
    assert load_data_key() == key


def test_encrypted_records_bound_to_tenant_and_resource(tmp_path):
    key = os.urandom(32)
    path = tmp_path / "tenant.sqlite3"
    store = TenantStore(path, key=key)
    for tenant in ("alpha", "beta"):
        store.register_tenant(tenant, "Synthetic")
        assert store.put_snapshot(tenant, "h", '{"node":"fixture-bank"}')
        assert not store.put_snapshot(tenant, "h", "{}")
        assert store.put_record(tenant, "r", "u", "report", "h", {"note": "fixture-note"})
    store.close()
    assert b"fixture-bank" not in path.read_bytes()
    assert b"fixture-note" not in path.read_bytes()
    with pytest.raises(InvalidTag):
        TenantStore(path, key=os.urandom(32))
    with pytest.raises(RuntimeError):
        TenantStore(path)
    store = TenantStore(path, key=key)
    assert store.get_record("alpha", "r")["data"] == {"note": "fixture-note"}
    assert store.list_records("beta")[0]["data"] == {"note": "fixture-note"}
    assert store.export_tenant_data("alpha")["snapshots"][0]["graph"] == {"node": "fixture-bank"}
    with store.transaction() as db:
        a, b = db.execute("SELECT data_json FROM tenant_records ORDER BY tenant_id").fetchall()
        assert a[0] != b[0]
        db.execute("UPDATE tenant_records SET data_json=? WHERE tenant_id=?", (a[0], "beta"))
    with pytest.raises(InvalidTag):
        store.get_record("beta", "r")
    store.close()


def test_no_silent_upgrade_from_plaintext(tmp_path):
    path = tmp_path / "existing.sqlite3"
    store = TenantStore(path)
    store.register_tenant("alpha", "Synthetic")
    store.put_snapshot("alpha", "h", "{}")
    store.close()
    with pytest.raises(RuntimeError):
        TenantStore(path, key=os.urandom(32))


def test_transport_headers_and_ambiguous_input(monkeypatch):
    monkeypatch.setitem(app.state._state, "tls_enabled", True)
    monkeypatch.setitem(app.state._state, "admission", Admission())
    client = TestClient(app)
    assert client.get("/health", headers={"x-forwarded-proto": "https"}).status_code == 403
    https = TestClient(app, base_url="https://testserver")
    response = https.get("/health")
    assert response.status_code == 200
    assert "max-age=31536000" in response.headers["strict-transport-security"]
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    for header in ("Authorization", "X-Nexus-Identity", "Content-Type"):
        r = https.post("/api/v1/sessions", headers=[(header, "a"), (header, "b")])
        assert r.status_code == 400
    assert https.post("/api/v1/sessions", headers={"Content-Encoding": "gzip"}).status_code == 415


def test_failed_identity_budget_is_peer_scoped(monkeypatch):
    gate = Admission()
    monkeypatch.setitem(app.state._state, "admission", gate)
    client = TestClient(app)
    for _ in range(10):
        gate.failed_auth("testclient")
    r = client.get("/api/v1/institutional/me", headers={"X-Forwarded-For": "elsewhere"})
    assert r.status_code == 429 and r.headers["retry-after"] == "60"
    assert client.get("/health").status_code == 200
    assert gate.enter("other", identity=True)
    gate.leave()


def test_public_session_creation_and_identity_abuse(tmp_path, monkeypatch):
    from fastapi import FastAPI, HTTPException
    from backend.api.gateway import install, router

    monkeypatch.setenv("NEXUS_STATE_DIR", str(tmp_path))
    service = FastAPI()
    install(service, "PUBLIC_DEMO")
    service.include_router(router, prefix="/api/v1")

    @service.get("/api/v1/institutional/me")
    def unauthorized():
        raise HTTPException(401)

    try:
        client = TestClient(service)
        for _ in range(10):
            assert client.get("/api/v1/institutional/me").status_code == 401
        assert client.get("/api/v1/institutional/me").status_code == 429
        for _ in range(8):
            assert client.post("/api/v1/sessions").status_code == 200
        assert client.post("/api/v1/sessions").status_code == 429
        assert client.get("/ready").status_code == 200
    finally:
        service.state.gateway.ledger.close()


def test_deployed_identity_and_quota_contract(tmp_path):
    """No external provider. Exercise the production app with local issuer and counter doubles."""
    import subprocess
    import sys

    key = tmp_path / "synthetic.key"
    key.write_bytes(os.urandom(32))
    env = dict(
        os.environ, APP_ENV="production", EXECUTION_MODE="PUBLIC_DEMO",
        NEXUS_PLANNER="offline", GRAPH_BACKEND="memory", AUTH_MODE="oidc",
        DEBUG="false", TLS_ENABLED="true", NEXUS_STATE_DIR=str(tmp_path),
        SECRET_PROVIDER="file", SECRETS_DIR=str(tmp_path), NEXUS_DATA_KEY_FILE=str(key),
        OIDC_ISSUER="https://issuer.invalid", OIDC_AUDIENCE="synthetic-test",
        OIDC_JWKS_URI="https://issuer.invalid/keys", METRICS_TOKEN=os.urandom(24).hex(),
        RATE_LIMIT_BACKEND="redis", REDIS_URL="rediss://quota.invalid",
        CORS_ORIGINS='["https://test.invalid"]', GEMINI_API_KEY="", ANTHROPIC_API_KEY="",
    )
    script = """
from backend.app.main import app
from backend.security.local_idp import LocalOIDCHarness
from fastapi.testclient import TestClient

issuer = LocalOIDCHarness(issuer="https://issuer.invalid", audience="synthetic-test")
app.state.oidc_verifier._fetcher = lambda uri: issuer.jwks()
seen = []
def count(key, limit):
    seen.append(key.split(':')[0])
    return True
app.state.shared_quota._increment = count
with TestClient(app, base_url="https://testserver") as client:
    me = "/api/v1/institutional/me"
    ai = "/api/v1/intelligence/models/status"
    assert client.get(me).status_code == 401
    assert client.get(ai).status_code == 401
    assert client.get("/docs").status_code == 404
    token = issuer.mint(roles=["analyst"])
    auth = {"Authorization": "Bearer " + token}
    assert client.get(me, headers=auth).status_code == 200
    assert {"peer", "tenant", "principal"} <= set(seen)
    assert client.get(ai, headers={"X-Nexus-Identity": token}).status_code == 200
    assert client.get(ai, headers={"X-Nexus-Identity": issuer.mint(roles=["viewer"])}).status_code == 403
    assert client.get(ai, headers={"X-Nexus-Identity": issuer.mint(ttl=-120)}).status_code == 401
    assert client.post("/api/v1/institutional/logout", headers=auth).status_code == 204
    assert client.get(ai, headers={"X-Nexus-Identity": token}).status_code == 401
    app.state.shared_quota._increment = lambda key, limit: not key.startswith("principal:")
    assert client.get(me, headers={"Authorization": "Bearer " + issuer.mint()}).status_code == 429
    def unavailable(key, limit):
        raise ConnectionError()
    app.state.shared_quota._increment = unavailable
    assert client.post("/api/v1/sessions").status_code == 429
"""
    subprocess.run([sys.executable, "-c", script], env=env, check=True, timeout=45)
