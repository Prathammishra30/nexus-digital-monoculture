"""Local synthetic register boundary check. Run from the repository root."""

import json
import time
from fastapi import HTTPException
from backend.services.gateway import ingest


def fixture(count):
    return json.dumps([
        dict(institution=f"SYNTHETIC Demo {i}", service="UPI",
             vendor=f"SYNTHETIC Provider {i}", vendor_category="switch",
             criticality=5, hosting_region=f"SYNTHETIC Location {i}",
             sub_vendor=f"SYNTHETIC Upstream {i}") for i in range(count)
    ]).encode()


for size in [0, 80, 81]:
    start = time.perf_counter()
    try:
        graph, _ = ingest(fixture(size), "application/json", "synthetic")
        assert size == 80
        print(size, len(graph.nodes), len(graph.edges), round((time.perf_counter()-start)*1000, 2), "ms")
    except HTTPException as error:
        assert size != 80 and error.status_code == 422
        print(size, error.status_code)
