"""Run the actual application on an ephemeral loopback port."""

import os
import socket
import tempfile
from threading import Thread
from time import sleep

import httpx
import uvicorn


def check(client):
    for path in ("/health", "/ready"):
        client.get(path).raise_for_status()
    prefix = "/api/v1"

    def visit(dataset):
        token = (
            client.post(prefix + "/sessions", params={"dataset_id": dataset})
            .raise_for_status()
            .json()["access_token"]
        )
        client.headers["Authorization"] = "Bearer " + token

    def get(path):
        return client.get(prefix + path).raise_for_status().json()

    def scenario(name):
        return (
            client.post(prefix + "/scenarios/" + name + "/run")
            .raise_for_status()
            .json()
        )

    visit("register-v1")

    def investigate(question):
        run = (
            client.post(
                prefix + "/intelligence/investigate", json={"question": question}
            )
            .raise_for_status()
            .json()
        )
        assert run["status"].startswith("COMPLETED"), run["status"]
        path = "/intelligence/runs/" + run["investigation_id"]
        assert get(path + "/events") == run["events"]
        return run, path

    oracle = (
        client.post(prefix + "/oracle/investigate", json={}).raise_for_status().json()
    )
    assert oracle["findings"]["oracle"]["evaluated"] == 4
    assert oracle["findings"]["oracle"]["strategy"] == "HEURISTIC_RANKING"
    missing = (
        client.post(prefix + "/mirror/experiments/mirror_oracle_unavailable/run")
        .raise_for_status()
        .json()
    )
    assert missing["comparison"]["fallback"] and missing["comparison"]["equal"]
    print("Oracle", oracle["findings"]["oracle"]["best"]["impact"], "fallback verified")
    visit("register-v1")
    ranking, path = investigate(
        "Which single dependency creates the largest systemic exposure in this synthetic banking ecosystem?"
    )
    assert ranking["target"] == "vendor:cbs-provider-a"
    analysis, path = investigate(
        "What happens if Shared TSP C becomes unavailable for 12 hours?"
    )
    assert [c["value"] for c in analysis["claims"]] == [12, 12, 38, 12, 60]
    visit("register-v1")
    for experiment in (
        "mirror_provider_failure",
        "mirror_verifier_failure",
        "mirror_telemetry_failure",
    ):
        mirror = (
            client.post(prefix + "/mirror/experiments/" + experiment + "/run")
            .raise_for_status()
            .json()
        )
        pair = mirror["comparison"]
        assert get("/mirror/experiments/runs/" + mirror["run_id"]) == mirror
        if experiment == "mirror_provider_failure":
            assert (
                pair["equal"]
                and pair["fallback"]
                and pair["fault"]["criticality_weighted_impact"] == 60
            )
        elif experiment == "mirror_verifier_failure":
            assert pair["equal"] is None and not mirror["fault"]["claims"]
        else:
            assert pair["equal"] and pair["telemetry"] == "DEGRADED"
        print(mirror["classification"], experiment, pair["equal"], pair["telemetry"])
    self_report, _ = investigate("What happens to NEXUS if Gemini becomes unavailable?")
    assert len(self_report["findings"]["mirror"]["controlled"]) == 3
    visit("register-v1")
    original = get("/graph")["snapshot_hash"]
    assert get("/risk/summary")["findings"]["nodes"] == 90
    outage = scenario("shared_tsp_outage")
    result = outage["findings"]
    counts = [
        len(result[k])
        for k in (
            "affected_institution_ids",
            "critical_service_instance_ids",
            "indeterminate_service_instance_ids",
        )
    ]
    assert counts == [12, 12, 38] and result["criticality_weighted_impact"] == 60
    for key in result["evidence_ids"]:
        assert get("/evidence/" + key)["findings"]["evidence_id"] == key
    assert get("/graph")["snapshot_hash"] == original
    visit("complete-v2")
    assert (
        client.get(prefix + "/simulations/" + outage["investigation_id"]).status_code
        == 404
    )
    assert client.get(prefix + path + "/events").status_code == 404
    mitigation, _ = investigate("Does our backup provider actually protect us?")
    assert mitigation["challenger"][0]["decision"] == "REJECTED"
    assert mitigation["comparisons"][0]["after"] == 0
    print(
        "Cortex",
        analysis["mode"],
        ranking["target"],
        mitigation["comparisons"][0]["provider"],
    )
    baseline = get("/graph")["snapshot_hash"]
    assert baseline != original
    assert (
        scenario("correlated_backup_failure")["findings"]["criticality_weighted_impact"]
        == 5
    )
    comparison = scenario("independent_backup_mitigation")
    pair = comparison["findings"]["comparisons"][0]
    assert pair["baseline"]["criticality_weighted_impact"] == 5
    assert pair["modified"]["criticality_weighted_impact"] == 0
    assert pair["restored_service_ids"] == ["service:demo:upi"]
    response = client.get(
        prefix + "/report",
        params={"simulation_id": comparison["investigation_id"], "format": "html"},
    )
    assert "With hypothetical backup" in response.raise_for_status().text
    assert get("/graph")["snapshot_hash"] == baseline
    print(
        "SYNTHETIC",
        counts,
        result["criticality_weighted_impact"],
        pair["impact_reduction"],
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as state, socket.socket() as sock:
        os.environ.update(
            NEXUS_STATE_DIR=state,
            NEXUS_PLANNER="offline",
            GRAPH_BACKEND="memory",
            EXECUTION_MODE="LOCAL_DEMO",
        )
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(
                "backend.app.main:app", log_level="error", proxy_headers=False
            )
        )
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                sleep(0.05)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{sock.getsockname()[1]}", trust_env=False
            ) as client:
                check(client)
        finally:
            server.should_exit = True
            thread.join(5)
