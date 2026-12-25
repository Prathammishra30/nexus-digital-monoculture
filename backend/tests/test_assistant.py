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
