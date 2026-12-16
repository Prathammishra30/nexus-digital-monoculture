"""Factory for selecting the configured :class:`graph.base.GraphStore`."""

from typing import Any

from graph.base import GraphStore
from graph.memory.networkx_store import NetworkXGraphStore
from graph.neo4j.adapter import Neo4jGraphStore


def create_graph_store(backend: str = "memory", **kwargs: Any) -> GraphStore:
    """Instantiate a graph store backend. Defaults to in-memory NetworkX."""
    normalized = (backend or "memory").strip().lower()
    if normalized in {"memory", "networkx", "in_memory"}:
        return NetworkXGraphStore()
    if normalized == "neo4j":
        return Neo4jGraphStore(**kwargs)
    raise ValueError(f"Unsupported graph backend '{backend}'; expected 'memory' or 'neo4j'")
