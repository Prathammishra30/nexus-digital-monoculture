#!/usr/bin/env python3
"""Representative Phase 5D local workload benchmark (no sockets, remote providers, or real bank data)."""

from __future__ import annotations

import json
import logging
import math
import os
import tempfile
import time
import tracemalloc
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from fastapi.testclient import TestClient

from backend.services.tenant_store import TenantStore
from discovery_engine.institution_register import load_register_into_graph
from graph import NetworkXGraphStore, snapshot_from_store
from nexus_domain import InstitutionVendorRegister, SimulationRequest
from risk_engine import CounterfactualEngine

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifacts" / "phase-5d" / "performance-benchmark.json"


def _stats(rows: list[tuple[float, int]]) -> dict:
    times = sorted(ms for ms, _ in rows)
    return {
        "n": len(rows),
        "errors": sum(code >= 500 for _, code in rows),
        "status_429": sum(code == 429 for _, code in rows),
        "p50_ms": round(times[math.ceil(len(times) * 0.50) - 1], 2),
        "p95_ms": round(times[math.ceil(len(times) * 0.95) - 1], 2),
        "p99_ms": round(times[math.ceil(len(times) * 0.99) - 1], 2),
    }


def _synthetic_register(row_count: int) -> InstitutionVendorRegister:
    services = ("UPI", "IMPS", "ATM", "CBS")
    rows = []
    for i in range(row_count):
        bank = f"SYNTHETIC Bank {(i // 4) + 1:03d}"
        svc = services[i % 4]
        vendor = f"Shared Vendor {i % 6}"
        rows.append(
            {
                "institution": bank,
                "service": svc,
                "vendor": vendor,
                "vendor_category": svc.lower(),
                "criticality": 5 if svc in ("UPI", "CBS") else 3,
                "hosting_region": f"region-{i % 2}",
            }
        )
    return InstitutionVendorRegister(records=rows)


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    samples: dict[str, list[tuple[float, int]]] = defaultdict(list)

    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            NEXUS_STATE_DIR=tmp,
            GRAPH_BACKEND="memory",
            EXECUTION_MODE="PUBLIC_DEMO",
            AUTH_MODE="demo",
            GEMINI_API_KEY="",
            NEXUS_PLANNER="offline",
        )
        from backend.app.main import app

        logging.disable(logging.INFO)
        cpu_start = time.process_time()
        wall_start = time.perf_counter()
        tracemalloc.start()

        with TestClient(app) as client:
            def issue(dataset="register-v1"):
                r = client.post("/api/v1/sessions", params={"dataset_id": dataset})
                r.raise_for_status()
                return {"Authorization": f"Bearer {r.json()['access_token']}"}

            def hit(label, method, path, headers, body=None):
                t0 = time.perf_counter()
                r = client.request(method, "/api/v1" + path, headers=headers, json=body)
                samples[label].append(((time.perf_counter() - t0) * 1000, r.status_code))
                return r

            for _ in range(12):
                auth = issue()
                backup = issue("complete-v2")
                hit("graph", "GET", "/graph", auth).raise_for_status()
                s1 = hit("single_outage", "POST", "/simulate/kill", auth, {"failed_dependency_ids": ["vendor:shared-tsp-c"]}).json()
                hit("multi_2_outage", "POST", "/simulate/kill", auth, {"failed_dependency_ids": ["vendor:shared-tsp-c", "vendor:cbs-provider-a"]}).raise_for_status()
                hit("multi_3_outage", "POST", "/simulate/kill", auth, {"failed_dependency_ids": ["vendor:shared-tsp-c", "vendor:cbs-provider-a", "vendor:upi-switch-provider-b"]}).raise_for_status()
                hit("multi_4_outage", "POST", "/simulate/kill", auth, {"failed_dependency_ids": ["vendor:shared-tsp-c", "vendor:cbs-provider-a", "vendor:upi-switch-provider-b", "vendor:atm-network-provider-d"]}).raise_for_status()
                hit("concentration", "GET", "/risk/concentration", auth).raise_for_status()
                hit("mitigation", "POST", "/scenarios/independent_backup_mitigation/run", backup, {}).raise_for_status()
                hit("ai_investigation_offline", "POST", "/intelligence/investigate", auth, {"question": "Shared TSP C outage"}).raise_for_status()
                hit("report_json", "GET", f"/report?simulation_id={s1['simulation_id']}&format=json", auth).raise_for_status()
                hit("report_html", "GET", f"/report?simulation_id={s1['simulation_id']}&format=html", auth).raise_for_status()
                app.state.gateway.revoke(auth["Authorization"].split()[1])
                app.state.gateway.revoke(backup["Authorization"].split()[1])

            # Concurrency: 2, 4, and 8 simultaneous clients (reset window to isolate /simulate/kill)
            from backend.api.gateway import Admission
            for width in (2, 4, 8):
                app.state.admission = Admission()
                tokens = [app.state.gateway.issue() for _ in range(width)]
                owners = [{"Authorization": f"Bearer {t}"} for t in tokens]
                barrier = Barrier(width)

                def worker(hdr):
                    barrier.wait(timeout=5)
                    t0 = time.perf_counter()
                    r = client.post(
                        "/api/v1/simulate/kill",
                        headers=hdr,
                        json={"failed_dependency_ids": ["vendor:shared-tsp-c"]},
                    )
                    return ((time.perf_counter() - t0) * 1000, r.status_code)

                with ThreadPoolExecutor(max_workers=width) as pool:
                    for _ in range(4):
                        for item in pool.map(worker, owners):
                            samples[f"concurrent_{width}"].append(item)
                for t in tokens:
                    app.state.gateway.revoke(t)

            # Ledger readiness
            for _ in range(50):
                t0 = time.perf_counter()
                assert app.state.gateway.ledger.ready()
                samples["sqlite_ledger_ready"].append(((time.perf_counter() - t0) * 1000, 200))

            # TenantStore multi-tenant read benchmark
            ts = TenantStore(Path(tmp) / "bench-inst.sqlite3")
            try:
                ts.register_tenant("t-alpha", "Alpha")
                ts.put_snapshot("t-alpha", "h-1", "{}")
                ts.put_record("t-alpha", "r-1", "u-1", "simulation", "h-1", {"impact": 60})
                for _ in range(50):
                    t0 = time.perf_counter()
                    assert ts.get_record("t-alpha", "r-1") is not None
                    samples["tenant_store_lookup"].append(((time.perf_counter() - t0) * 1000, 200))
            finally:
                ts.close()

        peak_bytes = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        wall_s = time.perf_counter() - wall_start
        cpu_s = time.process_time() - cpu_start

        # Direct engine scaling curve across larger dependency networks (80, 160, 320 rows)
        scaling = {}
        for count in (80, 160, 320):
            reg = _synthetic_register(count)
            store = NetworkXGraphStore()
            t0 = time.perf_counter()
            load_register_into_graph(reg, store)
            # Mark synthetic stress fixture edges VERIFIED to exercise full propagation traversal.
            for _, _, _, edata in store.raw_graph.edges(keys=True, data=True):
                edata["verification_status"] = "VERIFIED"
            snap = snapshot_from_store(store, max_nodes=2000, max_edges=4000)
            target_vendor = next(n.node_id for n in snap.nodes if n.entity_type.value == "vendor")
            eng = CounterfactualEngine(snap)
            res = eng.simulate(SimulationRequest(failed_dependency_ids=(target_vendor,)))
            scaling[f"{count}_rows"] = {
                "target": target_vendor,
                "nodes": len(snap.nodes),
                "edges": len(snap.edges),
                "unavailable": len(res.unavailable_service_instance_ids),
                "indeterminate": len(res.indeterminate_service_instance_ids),
                "impact": res.criticality_weighted_impact,
                "total_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

    total_calls = sum(len(v) for v in samples.values())
    report = {
        "throughput_calls_per_s": round(total_calls / wall_s, 2),
        "wall_seconds": round(wall_s, 3),
        "cpu_seconds": round(cpu_s, 3),
        "peak_python_traced_bytes": peak_bytes,
        "routes": {name: _stats(rows) for name, rows in samples.items()},
        "graph_scaling": scaling,
        "notes": "Loopback ASGI TestClient; excludes real TLS/network/Redis. concurrent_8 intentionally triggers admission 429 cap (4 active).",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
