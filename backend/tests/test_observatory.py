"""Browser-facing integrations, exercised through the real gateway."""
from fastapi.testclient import TestClient

from backend.app.main import app, settings
from backend.services.gateway import Gateway

API = "/api/v1"


def client(monkeypatch):
    gateway = Gateway("LOCAL_DEMO")
    monkeypatch.setitem(app.state._state, "gateway", gateway)
    c = TestClient(app)
    c.headers["Authorization"] = "Bearer " + gateway.issue()
    return c


def test_sample_download_and_upload(monkeypatch):
    c = client(monkeypatch)
    sample = c.get(API + "/register/sample.csv").raise_for_status()
    assert "SYNTHETIC" in sample.headers["content-disposition"]
    assert len(sample.text.splitlines()) == 51
    result = c.post(
        API + "/register/upload", content=sample.content, headers={"Content-Type": "text/csv"}
    )
    assert result.status_code == 200, result.text
    graph = c.get(API + "/graph").json()["findings"]
    assert (len(graph["nodes"]), len(graph["edges"])) == (90, 112)


def test_observatory_metrics(monkeypatch):
    c = client(monkeypatch)
    data = c.get(API + "/risk/summary").raise_for_status().json()["findings"]
    assert len(data["critical_allocations"]) == 8  # Direct vendors only.
    assert data["critical_allocations"]["vendor:shared-tsp-c"][:2] == [12, 49]
    card = c.get(API + "/oracle/model-card").raise_for_status().json()
    assert card["dataset"] == {"graphs": 136, "pairs": 5129}
    assert not card["eligible"]


def test_size_rejection_visible_only_to_allowed_origin(monkeypatch):
    c = client(monkeypatch)
    for origin in [*settings.cors_origins, "https://invalid.example"]:
        response = c.post(
            API + "/register/upload", content=b"x" * 65537, headers={"Origin": origin}
        )
        assert response.status_code == 413
        assert response.headers.get("access-control-allow-origin") == (
            origin if origin in settings.cors_origins else None
        )
