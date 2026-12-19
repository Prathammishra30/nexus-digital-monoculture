import json
import math
import sys

import pytest
from fastapi import HTTPException

from ai_engine.aegis import SIM, Budget, Gate, verify
from ai_engine.oracle import registry
from ai_engine.oracle.features import candidates, encode
from ai_engine.oracle.ranking import rank, search
from backend.services.gateway import Gateway
from graph import NetworkXGraphStore, snapshot_from_store
from research.oracle.dataset import CONFIG, OUT, exact, generate
from risk_engine import CounterfactualEngine


@pytest.fixture
def gate():
    g = Gateway("LOCAL_DEMO")
    t = g.issue()
    return Gate(g, t, g.sessions[t], Budget())


def test_manifest():
    rows = json.loads((OUT / "manifest.json").read_text())["graphs"]
    import hashlib

    assert (
        "sha256:" + hashlib.sha256((OUT / "manifest.json").read_bytes()).hexdigest()
        == registry.card()["manifest_sha256"]
    )
    assert len(rows) == sum(CONFIG["splits"].values())
    for k in ("seed", "snapshot", "wiring"):
        assert len({r[k] for r in rows}) == len(rows)
    assert all(r["pairs"] == math.comb(r["candidates"], 2) for r in rows)
    assert all((r["family"] == "regional") == (r["split"] == "regional") for r in rows)


@pytest.mark.parametrize(
    "family", ["hub", "distributed", "redundant", "upstream", "regional"]
)
def test_reproducible(family):
    g = generate(26, family)
    assert g.snapshot_hash == generate(26, family).snapshot_hash
    assert all(n.synthetic for n in g.nodes)
    f = encode(g)
    assert set(f) == {"ids", "pairs", "x", "z", "total", "scores"}
    first = exact(CounterfactualEngine(g), f["pairs"][0])
    assert first["indeterminate"] == 0 and first["impact"] <= f["total"]
    assert f == encode(g.model_copy(update={"nodes": tuple(reversed(g.nodes))}))


def test_incomplete():
    g = generate(26, "distributed", True)
    eng = CounterfactualEngine(g)
    assert any(exact(eng, p)["indeterminate"] > 0 for p in candidates(g)[1])


def test_limits(gate):
    store = NetworkXGraphStore()
    for i in range(25):
        store.upsert_node(
            "vendor:" + str(i),
            "vendor",
            "SYNTHETIC",
            {"source": "synthetic:test", "data_classification": "SYNTHETIC"},
        )
        if i == 0:
            assert not candidates(snapshot_from_store(store))[1]
    with pytest.raises(ValueError):
        candidates(snapshot_from_store(store))
    with pytest.raises(ValueError):
        registry.load("../file")


def test_tiny_exact(gate):
    # Use the real two-provider upload path through the gateway.
    rows = [
        {
            "institution": "SYNTHETIC",
            "service": s,
            "vendor": v,
            "vendor_category": "provider",
            "criticality": 5,
        }
        for s, v in [("CBS", "Alpha"), ("UPI", "Beta")]
    ]
    gate.gateway.execute(
        gate.token, "upload", {"id": "application/json"}, json.dumps(rows).encode()
    )
    result, claims = search(Gate(gate.gateway, gate.token, gate.session, Budget()))
    assert result["strategy"] == "EXACT_ENUMERATION" and result["complete"]
    assert result["evaluated"] == 1 and len(claims) == 5


def test_forged(gate):
    pair = candidates(gate.session.graph)[1][0]
    r = gate.call("risk", SIM, failed_dependency_ids=pair)
    r.findings["criticality_weighted_impact"] = 999
    with pytest.raises(HTTPException):
        verify(gate, r, pair)


@pytest.mark.parametrize("bad", ["missing", "checksum", "schema", "torch"])
def test_safe_fallback(gate, tmp_path, monkeypatch, bad):
    info = registry.card()
    if bad == "torch":
        monkeypatch.setitem(sys.modules, "torch", None)
    else:
        if bad == "schema":
            info["schema"] = "unknown"
        if bad == "checksum":
            (tmp_path / (info["selected"] + ".safetensors")).write_bytes(b"not weights")
        (tmp_path / "registry.json").write_text(json.dumps(info))
        monkeypatch.setattr(registry, "ROOT", tmp_path)
    assert rank(gate, research=True)["strategy"] == "ORACLE_FALLBACK"
    assert any(e.get("operation") == "fallback" for e in gate.events)


def test_timeout(gate, monkeypatch):
    monkeypatch.setattr(registry, "load", lambda: None)
    assert rank(gate, research=True, timeout=0)["strategy"] == "ORACLE_FALLBACK"


def test_disconnected():
    store = NetworkXGraphStore()
    for name in ("a", "b", "c"):
        store.upsert_node(
            "vendor:" + name,
            "vendor",
            "SYNTHETIC",
            {"source": "synthetic:test", "data_classification": "SYNTHETIC"},
        )
    f = encode(snapshot_from_store(store))
    assert f["scores"]["pruning"] == [0, 0, 0]


def test_non_finite_priority(gate, monkeypatch):
    monkeypatch.setattr(registry, "load", lambda: None)
    monkeypatch.setattr(
        registry, "predict", lambda model, f: [float("nan")] * len(f["pairs"])
    )
    assert rank(gate, research=True)["strategy"] == "ORACLE_FALLBACK"


def test_no_prediction_becomes_impact(gate, monkeypatch):
    monkeypatch.setattr(registry, "load", lambda: None)
    monkeypatch.setattr(
        registry, "predict", lambda model, f: [999999] * len(f["pairs"])
    )
    plan, claims = search(gate, research=True)
    assert plan["best"]["impact"] != 999999
    assert all(c.value != 999999 for c in claims)


def _directed_wl_hash(dag, *, node_attr: str = "kind", iterations: int = 5) -> str:
    """Version-stable directed Weisfeiler-Lehman hash (tracks in/out edges separately)."""
    import hashlib
    from collections import Counter

    def _digest(text: str) -> str:
        return hashlib.blake2b(text.encode("utf-8"), digest_size=16).hexdigest()

    labels = {n: str(dag.nodes[n].get(node_attr, "")) for n in dag.nodes()}
    history: list[tuple[str, int]] = []
    for _ in range(iterations):
        updated: dict[str, str] = {}
        for node in dag.nodes():
            in_lbl = sorted(labels[src] for src in dag.predecessors(node))
            out_lbl = sorted(labels[dst] for dst in dag.successors(node))
            updated[node] = _digest(f"{labels[node]}|in:{','.join(in_lbl)}|out:{','.join(out_lbl)}")
        labels = updated
        history.extend(sorted(Counter(labels.values()).items()))
    return _digest(repr(tuple(history)))


def test_topology_disjoint():
    import networkx as nx

    partitions = {}
    for row in json.loads((OUT / "manifest.json").read_bytes())["graphs"]:
        g = generate(row["seed"], row["family"], row["split"] == "incomplete")
        dag = nx.DiGraph()
        dag.add_nodes_from((n.node_id, {"kind": n.entity_type.value}) for n in g.nodes)
        dag.add_edges_from((e.source_id, e.target_id) for e in g.edges)
        key = _directed_wl_hash(dag, node_attr="kind", iterations=5)
        assert partitions.setdefault(key, row["split"]) == row["split"]
