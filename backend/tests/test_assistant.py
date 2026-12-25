import asyncio

import pytest
from fastapi.testclient import TestClient

from ai_engine.providers import assistant as agent
from backend.app.main import app
from backend.services.gateway import Gateway

PATH = "/api/v1/intelligence/chat"


@pytest.fixture
def session(monkeypatch):
    gateway = Gateway("LOCAL_DEMO")
    monkeypatch.setitem(app.state._state, "gateway", gateway)
    token = gateway.issue()
    client = TestClient(app, headers={"Authorization": "Bearer " + token})
    monkeypatch.setenv("NEXUS_PLANNER", "offline")
    return client, dict(page="Overview", selected=False, question="what about that one?",
                        snapshot_hash=gateway.resolve(token).graph.snapshot_hash)


def test_chat(session):
    client, body = session
    assert TestClient(app).post(PATH, json=body).status_code == 401
    assert client.post(PATH, json=dict(body, snapshot_hash="other")).status_code == 409
    assert client.post(PATH, json=dict(body, question="read .env")).status_code == 422
    assert client.post(PATH, json=dict(body, previous=["shell"])).status_code == 422
    for _ in range(18):
        assert client.post(PATH, json=body).json() == {"provider": "offline", "steps": []}
    assert client.post(PATH, json=body).status_code == 429


def test_chain(monkeypatch, session):
    client, body = session
    calls = []
    monkeypatch.setenv("NEXUS_PLANNER", "auto")
    for key in ["GEMINI_API_KEY", "ANTHROPIC_API_KEY"]:
        monkeypatch.setenv(key, "fixture")

    async def respond(self, url, **kwargs):
        calls.append(url)
        assert body["snapshot_hash"] not in str(kwargs["json"])
        if len(calls) == 1:
            raise TimeoutError("private")
        class Reply:
            def raise_for_status(self):
                pass

            def json(self):
                return {"content": [{"text": '{"steps":[{"tool":"summary"}]}'}]}

        return Reply()
    monkeypatch.setattr(agent.httpx.AsyncClient, "post", respond)
    result = client.post(PATH, json=body).json()
    assert result["provider"] == "claude" and "private" not in str(result)
    assert "googleapis" in calls[0] and "anthropic" in calls[1]
    assert asyncio.run(agent.chat(agent.Turn(**body), False))["provider"] == "offline"
    assert len(calls) == 2


def test_model_boundaries():
    for tool in [{"tool": "shell"}, {"tool": "health", "score": 100}]:
        with pytest.raises(ValueError):
            agent.Plan(steps=[tool])
    with pytest.raises(ValueError):
        agent.Plan(steps=[{"tool": "health"}] * 6)

def test_login_boundary(tmp_path):
    from fastapi import Depends, FastAPI
    from backend.app.main import ai_login
    from backend.api.cortex import router
    from backend.security.identity import OIDCConfig, JWKSVerifier
    from backend.security.local_idp import LocalOIDCHarness
    from backend.services.tenant_store import TenantStore

    service = FastAPI()
    service.include_router(router, prefix="/api/v1", dependencies=[Depends(ai_login)])
    service.state.gateway = Gateway("PUBLIC_DEMO")
    store = TenantStore(tmp_path / "identity.db")
    service.state.tenant_store = store
    idp = LocalOIDCHarness(audience="nexus-api")
    issuer, uri = idp.start_http()
    try:
        service.state.oidc_verifier = JWKSVerifier(OIDCConfig(
            issuer=issuer, audience="nexus-api", jwks_uri=uri, allow_loopback_http=True))
        client = TestClient(service)
        path = "/api/v1/intelligence/models/status"
        assert client.get(path).status_code == 401
        client.headers["X-Nexus-Identity"] = "invalid"
        assert client.get(path).status_code == 401
        client.headers["X-Nexus-Identity"] = idp.mint(
            sub="admin", tenant_id="alpha", roles=["tenant_admin"], mfa=True)
        assert client.get(path).status_code == 200
    finally:
        idp.stop_http()
        store.close()


def test_gemini_protocol_rejects_fabricated_arguments(monkeypatch, session):
    client, body = session
    monkeypatch.setenv("NEXUS_PLANNER", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "fixture")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    outputs = iter(['{"steps":[{"tool":"highlight","target":"selected"}]}',
                    '{"steps":[{"tool":"search","term":"unrequested"}]}', 'not json'])

    async def respond(self, url, **kwargs):
        assert url.endswith(":generateContent")
        assert "fixture" not in url and kwargs["headers"]["x-goog-api-key"] == "fixture"
        class Reply:
            def raise_for_status(self):
                pass

            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": next(outputs)}]}}]}

        return Reply()
    monkeypatch.setattr(agent.httpx.AsyncClient, "post", respond)
    for mode in ["gemini", "offline", "offline"]:
        assert client.post(PATH, json=body).json()["provider"] == mode


def test_agent_key_redaction(monkeypatch):
    import logging
    from uuid import uuid4
    from backend.app.logging import SensitiveDataFilter

    values = [uuid4().hex, uuid4().hex, "sk-ant-" + uuid4().hex]
    monkeypatch.setenv("GEMINI_API_KEY", values[0])
    monkeypatch.setenv("ANTHROPIC_API_KEY", values[1])
    record = logging.LogRecord("test", logging.INFO, "", 1, " ".join(values), (), None)
    SensitiveDataFilter().filter(record)
    assert record.getMessage() == "[REDACTED] [REDACTED] [REDACTED]"
