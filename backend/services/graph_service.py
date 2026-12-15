"""NEXUS Graph Persistence Service.

Provides high-level graph interactions for persisting entities,
creating dependency edges, and running traversal algorithms behind :class:`GraphStore`.
"""

from typing import Any, Dict, List, Optional

from graph import GraphStore, NetworkXGraphStore


class GraphService:
    """Service wrapping a :class:`graph.GraphStore` implementation."""

    def __init__(self, graph_store: Optional[GraphStore] = None) -> None:
        """Initialize GraphService with a GraphStore (defaults to in-memory NetworkX)."""
        self.store: GraphStore = graph_store or NetworkXGraphStore()

    async def upsert_repository_node(self, repo_data: Dict[str, Any]) -> str:
        """Create or update a Repository/Application node in the graph."""
        node_id = repo_data["id"]
        name = repo_data.get("name", node_id)
        return self.store.upsert_node(
            node_id=node_id,
            node_type=repo_data.get("node_type", "application"),
            name=name,
            properties=repo_data,
        )

    async def upsert_dependency_node(self, dep_data: Dict[str, Any]) -> str:
        """Create or update a Dependency/Package/Provider node in the graph."""
        node_id = dep_data["id"]
        name = dep_data.get("name", node_id)
        return self.store.upsert_node(
            node_id=node_id,
            node_type=dep_data.get("node_type", dep_data.get("layer", "package")),
            name=name,
            properties=dep_data,
        )

    async def create_dependency_edge(
        self,
        from_id: str,
        to_id: str,
        edge_type: str = "DEPENDS_ON",
        properties: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Create a directed relationship between two existing entities."""
        self.store.upsert_edge(
            source_id=from_id,
            target_id=to_id,
            relationship_type=edge_type,
            properties=properties,
        )
        return True

    async def get_graph_snapshot(self) -> Dict[str, Any]:
        """Return full nodes, edges, and stats from the active graph store."""
        return self.store.snapshot()
