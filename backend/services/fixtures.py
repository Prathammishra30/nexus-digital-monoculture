"""Server-selected synthetic cases."""

import json
from pathlib import Path

from discovery_engine.institution_register import load_sample_register_into_memory
from graph import snapshot_from_store, NetworkXGraphStore

CONFIG = Path(__file__).resolve().parents[2] / "config"
RBI = json.loads((CONFIG / "regulatory_map.json").read_bytes())
TSP = json.loads((CONFIG / "scenarios/shared_tsp_outage.json").read_bytes())[
    "target_node_id"
]


def fixtures():
    store = NetworkXGraphStore()
    attrs = dict(
        source="synthetic:complete-v2",
        data_classification="SYNTHETIC",
        verification_status="VERIFIED",
    )
    for key in (
        "institution:demo",
        "service:demo:upi",
        "vendor:tsp",
        "vendor:backup",
        "vendor:independent",
        "region:shared",
        "region:other",
    ):
        store.upsert_node(key, key.split(":")[0], key, attrs)
    service = "service:demo:upi"
    store.upsert_node(
        service, "service", "UPI", dict(attrs, service="UPI", criticality=5)
    )
    store.upsert_edge("institution:demo", service, "OFFERS_SERVICE", attrs)
    for vendor, role in [("vendor:tsp", "primary"), ("vendor:backup", "backup")]:
        store.upsert_edge(
            service,
            vendor,
            "DEPENDS_ON",
            dict(
                attrs,
                dependency_semantics="ALTERNATIVE",
                alternative_group_id="group:upi",
                readiness="READY",
                provider_role=role,
            ),
        )
        store.upsert_edge(vendor, "region:shared", "HOSTED_IN", attrs)
    store.upsert_edge("vendor:independent", "region:other", "HOSTED_IN", attrs)
    return {
        "register-v1": snapshot_from_store(load_sample_register_into_memory()[0]),
        "complete-v2": snapshot_from_store(store),
    }


SCENARIOS = {
    "shared_tsp_outage": ("register-v1", TSP),
    "correlated_backup_failure": ("complete-v2", "region:shared"),
    "independent_backup_mitigation": ("complete-v2", "region:shared"),
}
