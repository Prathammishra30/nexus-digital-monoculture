"""SYNTHETIC bounded pair corpus. No external data."""

import hashlib
import itertools
import json
import random
import time
from pathlib import Path

from graph import NetworkXGraphStore, snapshot_from_store
from nexus_domain import SimulationRequest
from risk_engine import CounterfactualEngine

ROOT = Path(__file__).parent
CONFIG = json.loads((ROOT / "small.json").read_text())
OUT = ROOT / "results"
CACHE = ROOT / ".cache"
SIMULATOR = "git:5317a222227d138386d2a4bdd085c9239663afbf"
FAMILIES = ["hub", "distributed", "redundant", "upstream"]


def generate(seed, family, incomplete=False):
    r = random.Random(seed)
    store = NetworkXGraphStore()
    attrs = {
        "source": "synthetic:oracle",
        "data_classification": "SYNTHETIC",
        "verification_status": "VERIFIED",
    }

    def node(kind, index, **kwargs):
        key = f"{kind}:{index}"
        store.upsert_node(key, kind, key, dict(attrs, **kwargs))
        return key

    def edge(a, b, relation="DEPENDS_ON", **kwargs):
        store.upsert_edge(a, b, relation, dict(attrs, **kwargs))

    regions = [node("region", j) for j in range(r.randint(2, 3))]
    upstream = [
        node("sub_vendor", j)
        for j in range(2 if family in ("upstream", "regional") else r.randint(0, 1))
    ]
    vendors = [node("vendor", j) for j in range(r.randint(4, 7))]
    for j, p in enumerate(upstream + vendors):
        host = regions[0] if family == "regional" and j % 4 else r.choice(regions)
        if (
            p in vendors
            and upstream
            and r.random() < (0.85 if family == "upstream" else 0.4)
        ):
            edge(p, r.choice(upstream))
        else:
            edge(
                p,
                host,
                "HOSTED_IN",
                dependency_semantics="UNKNOWN"
                if incomplete and j % 2 == 0
                else "REQUIRED",
            )
    for i in range(r.randint(4, 10)):
        bank = node("institution", i)
        for kind in r.sample(["CBS", "UPI", "ATM"], r.randint(1, 3)):
            service = node(
                "service",
                f"{i}:{kind.lower()}",
                criticality=r.randint(1, 5),
                service=kind,
            )
            edge(bank, service, "OFFERS_SERVICE")
            primary = (
                vendors[0]
                if family == "hub" and r.random() < 0.8
                else r.choice(vendors)
            )
            if r.random() < (0.85 if family == "redundant" else 0.32):
                backup = r.choice([v for v in vendors if v != primary])
                for provider, role in [(primary, "primary"), (backup, "backup")]:
                    edge(
                        service,
                        provider,
                        dependency_semantics="ALTERNATIVE",
                        alternative_group_id="group:" + service,
                        readiness="READY",
                        provider_role=role,
                    )
            else:
                edge(service, primary)
    return snapshot_from_store(store)


def exact(engine, pair):
    result = engine.simulate(SimulationRequest(failed_dependency_ids=pair))
    return {
        "pair": pair,
        "impact": result.criticality_weighted_impact,
        "institutions": len(result.affected_institution_ids),
        "critical": len(result.critical_service_instance_ids),
        "indeterminate": len(result.indeterminate_service_instance_ids),
    }


def fingerprint(graph):
    # Excludes labels, criticalities and evidence. Group repeated wiring together.
    edges = sorted((e.source_id, e.target_id, e.relationship_type) for e in graph.edges)
    return "sha256:" + hashlib.sha256(json.dumps(edges).encode()).hexdigest()


def generate_all():
    start = time.perf_counter()
    OUT.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    seen = set()
    manifest = []
    for j, (split, count) in enumerate(CONFIG["splits"].items()):
        for i in range(count):
            seed = CONFIG["seed"] + j * 10000 + i
            family = "regional" if split == "regional" else FAMILIES[i % 4]
            graph = generate(seed, family, split == "incomplete")
            wiring = fingerprint(graph)
            if wiring in seen:
                raise ValueError("duplicate topology")
            seen.add(wiring)
            ids = sorted(
                n.node_id
                for n in graph.nodes
                if n.entity_type.value in ("vendor", "region", "sub_vendor")
            )
            engine = CounterfactualEngine(graph)
            labels = [exact(engine, p) for p in itertools.combinations(ids, 2)]
            if split != "incomplete" and any(x["indeterminate"] for x in labels):
                raise ValueError("unknown complete label")
            blob = json.dumps(labels, sort_keys=True).encode()
            (CACHE / f"{seed}.json").write_bytes(blob)
            manifest.append(
                {
                    "seed": seed,
                    "split": split,
                    "family": family,
                    "snapshot": "sha256:" + graph.snapshot_hash,
                    "wiring": wiring,
                    "nodes": len(graph.nodes),
                    "edges": len(graph.edges),
                    "candidates": len(ids),
                    "pairs": len(labels),
                    "labels_sha256": "sha256:" + hashlib.sha256(blob).hexdigest(),
                }
            )
            if i == 0:
                print(
                    split,
                    len(labels),
                    round(time.perf_counter() - start, 2),
                    flush=True,
                )
    # Explicit line endings keep the recorded byte-level digest portable.
    document = json.dumps(
        {"classification": "SYNTHETIC", "simulator": SIMULATOR, "graphs": manifest},
        indent=2,
    )
    (OUT / "manifest.json").write_bytes(document.encode())
    print("seconds", time.perf_counter() - start)


def records(split):
    for row in json.loads((OUT / "manifest.json").read_text())["graphs"]:
        if row["split"] != split:
            continue
        graph = generate(row["seed"], row["family"], split == "incomplete")
        blob = (CACHE / f"{row['seed']}.json").read_bytes()
        if (
            "sha256:" + graph.snapshot_hash != row["snapshot"]
            or "sha256:" + hashlib.sha256(blob).hexdigest() != row["labels_sha256"]
        ):
            raise ValueError("corpus mismatch")
        yield row, graph, json.loads(blob)


if __name__ == "__main__":
    generate_all()
