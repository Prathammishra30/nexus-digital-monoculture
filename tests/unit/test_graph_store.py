"""Unit tests for the GraphStore abstraction, NetworkX default, and Neo4j adapter."""

from datetime import datetime, timezone

import pytest

from backend.models.dependency import LayerType
from backend.models.intelligence import ConfidenceStatus as ApiConfidenceStatus
from graph import GraphStore, Neo4jGraphStore, NetworkXGraphStore, create_graph_store
from nexus_domain import CanonicalEntity, ConfidenceStatus, EntityLayer, GraphRelationship


def test_domain_enums_are_deduplicated():
    assert LayerType is EntityLayer
    assert ApiConfidenceStatus is ConfidenceStatus


def test_default_factory_returns_networkx_store():
    store = create_graph_store()
    assert isinstance(store, GraphStore)
    assert isinstance(store, NetworkXGraphStore)
    health = store.healthcheck()
    assert health["backend"] == "networkx"
    assert health["connected"] is True


def test_networkx_store_persistence_and_reverse_reachability():
    store = NetworkXGraphStore()
    store.upsert_node("inst:a", "institution", "Bank A")
    store.upsert_node("svc:a:upi", "service", "UPI")
    store.upsert_node("vendor:tsp_c", "vendor", "Shared TSP C")

    store.upsert_edge("inst:a", "svc:a:upi", "PROVIDES")
    store.upsert_edge("svc:a:upi", "vendor:tsp_c", "DEPENDS_ON")

    assert store.stats() == {"nodes": 3, "edges": 2}
    assert store.get_node("vendor:tsp_c")["name"] == "Shared TSP C"
    assert [n["id"] for n in store.get_neighbors("svc:a:upi", direction="in")] == ["inst:a"]

    upstream = store.reverse_reachable("vendor:tsp_c")
    distances = {item["id"]: item["distance"] for item in upstream}
    assert distances == {"svc:a:upi": 1, "inst:a": 2}


def test_networkx_store_accepts_canonical_domain_contracts():
    store = NetworkXGraphStore()
    app_entity = CanonicalEntity(
        id="repo:demo",
        name="demo",
        entity_type="repository",
        layer=EntityLayer.APPLICATION,
        source="fixture",
        confidence=1.0,
        confidence_status=ConfidenceStatus.CONFIRMED,
        observed_at=datetime.now(timezone.utc),
    )
    pkg_entity = CanonicalEntity(
        id="pkg:fastapi",
        name="fastapi",
        entity_type="package",
        layer=EntityLayer.PACKAGE,
        source="fixture",
        confidence=1.0,
        confidence_status=ConfidenceStatus.CONFIRMED,
        observed_at=datetime.now(timezone.utc),
    )
    rel = GraphRelationship(source_id="repo:demo", relationship_type="DEPENDS_ON", target_id="pkg:fastapi")

    store.upsert_entity(app_entity)
    store.upsert_entity(pkg_entity)
    store.upsert_relationship(rel)

    assert store.stats() == {"nodes": 2, "edges": 1}
    assert store.list_nodes("application")[0]["id"] == "repo:demo"


def test_networkx_store_rejects_edge_for_missing_node():
    store = NetworkXGraphStore()
    store.upsert_node("inst:a", "institution", "Bank A")
    with pytest.raises(KeyError):
        store.upsert_edge("inst:a", "missing:node", "DEPENDS_ON")


class _FakeNeo4jClient:
    driver_available = True

    def __init__(self) -> None:
        self.queries: list[tuple[str, dict | None]] = []
        self.connected = False

    def connect(self) -> None:
        self.connected = True

    def close(self) -> None:
        self.connected = False

    def verify_connectivity(self) -> bool:
        return self.connected

    def execute_query(self, query: str, parameters=None):
        self.queries.append((query, parameters))
        if "RETURN count(n)" in query or "RETURN count(r)" in query:
            return [{"count": 0}]
        if "RETURN elementId(r)" in query:
            return [{"rel_id": "1"}]
        return []


def test_neo4j_adapter_implements_graph_store_interface():
    fake_client = _FakeNeo4jClient()
    adapter = Neo4jGraphStore(client=fake_client)
    assert isinstance(adapter, GraphStore)

    adapter.connect()
    assert adapter.healthcheck()["connected"] is True
    adapter.upsert_node("n1", "vendor", "Vendor 1")
    adapter.upsert_edge("n1", "n1", "DEPENDS_ON")
    assert len(fake_client.queries) >= 2
    adapter.close()
    assert adapter.healthcheck()["connected"] is False
