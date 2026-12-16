"""NEXUS Graph Persistence Package.

Defaults to an in-memory NetworkX graph store behind :class:`GraphStore`,
while retaining Neo4j as an optional adapter.
"""

from .base import GraphStore
from .factory import create_graph_store
from .memory.networkx_store import NetworkXGraphStore
from .neo4j.adapter import Neo4jGraphStore
from .neo4j.client import Neo4jClient
from .snapshot import GraphSnapshotError, snapshot_from_store

__all__ = [
    "GraphStore",
    "NetworkXGraphStore",
    "Neo4jClient",
    "Neo4jGraphStore",
    "create_graph_store",
    "GraphSnapshotError",
    "snapshot_from_store",
]
