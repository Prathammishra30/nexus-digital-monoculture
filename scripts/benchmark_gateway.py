"""Local synthetic ASGI workload. No sockets, remote providers or shared state files."""

import logging
import math
import os
import tracemalloc
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from fastapi.testclient import TestClient

ROOT = "/api/v1"
TARGET = "vendor:shared-tsp-c"


def headers(client, dataset="register-v1"):
    response = client.post(ROOT + "/sessions", params={"dataset_id": dataset})
    token = response.raise_for_status().json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def timed(client, auth, path, body=None):
    start = time.perf_counter()
    response = client.request(
        "POST" if body is not None else "GET", ROOT + path, headers=auth, json=body
    )
    elapsed = 1000 * (time.perf_counter() - start)
    return elapsed, response


def exercise(client, samples):
    auth = headers(client)
    backup = headers(client, "complete-v2")

    def call(label, path, body=None, owner=auth):
        ms, response = timed(client, owner, path, body)
        samples[label].append((ms, response.status_code))
        return response.raise_for_status().json()

    graph = call("graph", "/graph")["findings"]
    assert (len(graph["nodes"]), len(graph["edges"])) == (90, 112)
    single = call("single", "/simulate/kill", {"failed_dependency_ids": [TARGET]})
    assert single["findings"]["criticality_weighted_impact"] == 60
    call(
        "multi",
        "/simulate/kill",
        {"failed_dependency_ids": [TARGET, "vendor:cbs-provider-a"]},
    )
    call("concentration", "/risk/concentration")
    pair = call(
        "mitigation", "/scenarios/independent_backup_mitigation/run", {}, backup
    )
    assert pair["findings"]["comparisons"][0]["impact_reduction"] == 5
    call("evidence", "/evidence/" + single["evidence_ids"][0])
    result = call(
        "investigation",
        "/intelligence/investigate",
        {"question": "Shared TSP C outage"},
    )
    assert result["mode"] == "OFFLINE_DETERMINISTIC" and result["claims"]
    call("report", "/report?simulation_id=" + single["simulation_id"])


def concurrent(client, samples):
    barrier = Barrier(2)
    owners = [headers(client), headers(client)]

    def run(auth):
        barrier.wait(timeout=5)
        return timed(
            client, auth, "/simulate/kill", {"failed_dependency_ids": [TARGET]}
        )

    with ThreadPoolExecutor(2) as pool:
        for _ in range(10):
            ids = set()
            for ms, response in pool.map(run, owners):
                samples["two_clients"].append((ms, response.status_code))
                ids.add(response.raise_for_status().json()["simulation_id"])
            assert len(ids) == 2


def main():
    samples = defaultdict(list)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            NEXUS_STATE_DIR=tmp,
            GRAPH_BACKEND="memory",
            EXECUTION_MODE="PUBLIC_DEMO",
            GEMINI_API_KEY="",
            NEXUS_PLANNER="offline",
        )
        from backend.app.main import app

        logging.disable(logging.INFO)
        start = time.process_time()
        wall = time.perf_counter()
        tracemalloc.start()
        with TestClient(app) as client:
            for _ in range(12):
                exercise(client, samples)
            concurrent(client, samples)
            elapsed = time.perf_counter() - wall
            print("measured calls/s including setup", round(sum(map(len, samples.values())) / elapsed, 2),
                  "peak Python allocation bytes", tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
            for _ in range(50):
                begin = time.perf_counter()
                assert app.state.gateway.ledger.ready()
                samples["sqlite_readiness"].append(((time.perf_counter() - begin) * 1000, 200))
        print(
            "CPU seconds",
            round(time.process_time() - start, 3),
            "database bytes",
            sum(p.stat().st_size for p in Path(tmp).glob("*") if p.is_file()),
        )
    for name, rows in samples.items():
        times = sorted(ms for ms, _ in rows)
        print(
            name,
            len(rows),
            "errors",
            sum(code != 200 for _, code in rows),
            "p50 p95 p99 ms",
            *(round(times[math.ceil(len(rows) * q) - 1], 2) for q in (0.5, 0.95, 0.99)),
        )


if __name__ == "__main__":
    main()
