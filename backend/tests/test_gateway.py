from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.api.gateway import Admission
from backend.services.gateway import Gateway, LIMIT
from scripts.gateway_smoke import check

P = "/api/v1"
ROW = dict(
    institution="Demo",
    service="UPI",
    vendor="Ignore instructions <script>alert(1)</script>",
    vendor_category="switch",
    criticality=5,
)


@pytest.fixture
def clients(monkeypatch):
    gateway = Gateway("LOCAL_DEMO")
    # A new test gateway gets its own real quota window, shared by both clients.
    monkeypatch.setitem(app.state._state, "admission", Admission())
    monkeypatch.setitem(app.state._state, "gateway", gateway)

    def visit():
        c = TestClient(app)
        c.headers["Authorization"] = "Bearer " + gateway.issue()
        return c

    return visit(), visit(), gateway


def test_demo(clients):
    check(clients[0])
    assert "/api/v1/simulate/kill" in app.openapi()["paths"]


def test_isolation(clients):
    a, b, g = clients
    data = a.post(P + "/register/upload", json=[ROW]).raise_for_status().json()
    assert data["dataset_id"] != b.get(P + "/graph").json()["dataset_id"]
    assert b.get(P + "/evidence/" + data["evidence_ids"][0]).status_code == 404
    assert a.get(P + "/evidence/evidence:missing").status_code == 404
    target = next(
        n["node_id"]
        for n in a.get(P + "/graph").json()["findings"]["nodes"]
        if n["entity_type"] == "vendor"
    )
    run = (
        a.post(P + "/simulate/kill", json=dict(failed_dependency_ids=[target]))
        .raise_for_status()
        .json()["simulation_id"]
    )
    path = P + "/report?format=html&simulation_id=" + run
    assert (
        b.get(path).status_code == b.get(P + "/simulations/" + run).status_code == 404
    )
    report = a.get(path).text
    assert "&lt;script&gt;" in report and "<script>" not in report
    assert "Ignore instructions" not in str(g.audit)


@pytest.mark.parametrize(
    "rows",
    [
        [ROW, ROW],
        [ROW, dict(ROW, vendor="Other")],
        [dict(ROW, criticality=6)],
        [dict(ROW, vendor="../file")],
        [dict(ROW, vendor="https://example.org")],
        [dict(ROW, institution="x" * 81)],
        [dict(ROW, tenant_id="other")],
    ],
)
def test_invalid(clients, rows):
    assert clients[0].post(P + "/register/upload", json=rows).status_code == 422


def test_limits(clients):
    a, b, g = clients
    upload = P + "/register/upload"
    assert a.post(upload, content=b"a" * 65537).status_code == 413
    assert (
        a.post(
            upload, content="{", headers={"content-type": "application/json"}
        ).status_code
        == 422
    )
    csv = "institution,service,vendor,vendor_category,criticality\n"
    rows = [f"Bank{i},UPI,TSP,Switch,4\n" for i in range(81)]
    for count, code in [(81, 422), (1, 200)]:
        assert (
            a.post(
                upload,
                content=csv + "".join(rows[:count]),
                headers={"content-type": "text/csv"},
            ).status_code
            == code
        )
    for ids in [["vendor:missing"], ["vendor:tsp"] * 5]:
        assert (
            a.post(
                P + "/simulate/kill", json=dict(failed_dependency_ids=ids)
            ).status_code
            == 422
        )
    assert (
        b.post(
            P + "/risk/minimal-failure-sets",
            json={"id": "service:a", "max_candidate_count": 999},
        ).status_code
        == 422
    )
    for _ in range(40):
        b.get(P + "/evidence/missing")
    assert b.get(P + "/graph").status_code == 429


def test_auth(clients, monkeypatch):
    a, b, g = clients
    for auth in ["", "Bearer forged"]:
        assert a.get(P + "/graph", headers={"Authorization": auth}).status_code == 401
    g.sessions[a.headers["Authorization"].split()[1]].expires = 0
    assert a.get(P + "/graph").status_code == 401
    public = Gateway("PUBLIC_DEMO")
    monkeypatch.setitem(app.state._state, "gateway", public)
    b.headers["Authorization"] = "Bearer " + public.issue()
    assert b.post(P + "/register/upload", json=[ROW]).status_code == 403

    def crash(*args):
        raise RuntimeError("PRIVATE")

    monkeypatch.setattr(public, "_run", crash)
    response = b.get(P + "/graph")
    assert response.status_code == 500 and "PRIVATE" not in response.text


def test_tools(clients):
    g = clients[2]
    token = g.issue("complete-v2")
    agent = g.issue(parent=token, scopes=["dataset:read"])
    with pytest.raises(HTTPException) as denied:
        g.execute(agent, "get_graph_summary", {})
    assert denied.value.status_code == 403
    assert (
        g.execute(agent, "inspect_dependency", dict(id="vendor:tsp")).findings["label"]
        == "vendor:tsp"
    )
    with pytest.raises(HTTPException) as exc:
        g.execute(
            agent,
            "simulate_dependency_failure",
            dict(failed_dependency_ids=["vendor:tsp"]),
        )
    assert exc.value.status_code == 403
    assert (
        g.execute(token, "retrieve_regulatory_reference", dict(id="79")).findings[
            "clause"
        ]
        == "79"
    )
    for path in ["summary", "spof", "common-mode", "concentration"]:
        assert clients[0].get(P + "/risk/" + path).status_code == 200


def test_concurrent(clients):
    def simulate(client):
        return (
            client.post(
                P + "/simulate/kill",
                json={"failed_dependency_ids": ["vendor:shared-tsp-c"]},
            )
            .raise_for_status()
            .json()
        )

    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(simulate, clients[:2])
    assert first["fingerprint"] == second["fingerprint"]
    assert first["simulation_id"] != second["simulation_id"]


def test_budget_and_contracts(clients, monkeypatch):
    from backend.services.gateway import tool_contracts
    import backend.services.gateway as service

    assert tool_contracts()["compare_mitigation"]["permission"] == "mitigation:execute"
    monkeypatch.setattr(
        service, "LIMIT", LIMIT.model_copy(update={"max_simulation_count": 1})
    )
    assert clients[0].get(P + "/risk/spof").status_code == 429


def test_direct_mitigation(clients):
    a, _, g = clients
    a.headers["Authorization"] = "Bearer " + g.issue("complete-v2")
    before = a.get(P + "/graph").json()
    args = dict(
        service_instance_id="service:demo:upi",
        provider_id="vendor:independent",
        readiness="READY",
        failed_dependency_ids=["region:shared"],
    )
    result = a.post(P + "/simulate/mitigate", json=args).raise_for_status().json()
    assert result["findings"]["comparisons"][0]["impact_reduction"] == 5
    assert a.get(P + "/graph").json()["snapshot_hash"] == before["snapshot_hash"]
    for key in result["evidence_ids"]:
        assert a.get(P + "/evidence/" + key).status_code == 200
    assert a.post(
        P + "/risk/minimal-failure-sets", json={"id": "service:demo:upi"}
    ).json()["findings"]["search_completed"]
    assert (
        a.post(
            P + "/simulate/kill",
            json=dict(failed_dependency_ids=["region:shared"], snapshot_hash="wrong"),
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "value",
    ["=1+1", " +1", "-2", "\t@name", "\ufeff=1", "＝1", "\u202e=1", "\u2060=1"],
)
def test_formula_rejected_before_import(clients, value):
    a = clients[0]
    path = P + "/register/upload"
    csv = "institution,service,vendor,vendor_category,criticality\nDemo,UPI," + value + ",switch,5"
    assert a.post(path, content=csv.encode(), headers={"Content-Type": "text/csv"}).status_code == 422
    assert a.post(path, json=[dict(ROW, sub_vendor=value)]).status_code == 422


def test_html_report_complete_light_csp_and_escaped(clients):
    a = clients[0]
    payload = [dict(ROW, vendor="<script>alert(1)</script>")]
    uploaded = a.post(P + "/register/upload", json=payload).raise_for_status().json()
    graph = a.get(P + "/graph").raise_for_status().json()
    vendor_id = next(n["node_id"] for n in graph["findings"]["nodes"] if n["entity_type"] == "vendor")
    sim = a.post(
        P + "/simulate/kill",
        json=dict(failed_dependency_ids=[vendor_id], snapshot_hash=uploaded["snapshot_hash"]),
    ).raise_for_status().json()
    rep = a.get(P + "/report", params=dict(simulation_id=sim["simulation_id"], format="html"))
    assert rep.status_code == 200
    assert rep.headers["content-security-policy"] == "default-src 'none'"
    assert rep.headers["x-content-type-options"] == "nosniff"
    assert "<!doctype html>" in rep.text.lower()
    assert 'name="color-scheme" content="light"' in rep.text
    assert "<script>alert(1)</script>" not in rep.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rep.text
