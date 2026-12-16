"""Provider-neutral graph persistence interface for NEXUS.

Both the default in-memory NetworkX graph store and the optional Neo4j adapter
implement this interface so upper layers never couple to a specific database.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from nexus_domain import CanonicalEntity, GraphRelationship


class GraphStore(ABC):
    """Abstract graph storage and traversal contract."""

    backend_name: str = "abstract"

    @abstractmethod
    def connect(self) -> None:
        """Initialize backing graph storage or connection pool."""

    @abstractmethod
    def close(self) -> None:
        """Release graph resources cleanly."""

    @abstractmethod
    def healthcheck(self) -> Dict[str, Any]:
        """Return connectivity and basic graph size metadata."""

    @abstractmethod
    def clear(self) -> None:
        """Remove all nodes and edges from the graph."""

    @abstractmethod
    def upsert_node(
        self,
        node_id: str,
        node_type: str,
        name: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Create or update a node identified by ``node_id``."""

    @abstractmethod
    def upsert_edge(
        self,
        source_id: str,
        target_id: str,
        relationship_type: str,
        properties: Optional[Dict[str, Any]] = None,
        edge_id: Optional[str] = None,
    ) -> None:
        """Create or update a directed relationship between two existing nodes.

        ``edge_id`` is optional for legacy callers.  When supplied it preserves
        distinct same-type relationships between the same nodes rather than
        collapsing them into one mutable relationship-type key.
        """

    @abstractmethod
    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a single node record by ID, or ``None`` if absent."""

    @abstractmethod
    def list_nodes(self, node_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return nodes, optionally filtered by ``node_type``."""

    @abstractmethod
    def list_edges(self, relationship_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return edges, optionally filtered by ``relationship_type``."""

    @abstractmethod
    def get_neighbors(
        self,
        node_id: str,
        direction: str = "out",
        relationship_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Return adjacent nodes in ``out``, ``in``, or ``both`` direction."""

    @abstractmethod
    def reverse_reachable(
        self,
        target_id: str,
        max_depth: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Return upstream nodes that can reach ``target_id`` along directed edges."""

    @abstractmethod
    def stats(self) -> Dict[str, int]:
        """Return ``{"nodes": int, "edges": int}`` counts."""

    def snapshot(self) -> Dict[str, Any]:
        """Return a serializable full-graph snapshot."""
        return {
            "backend": self.backend_name,
            "nodes": self.list_nodes(),
            "edges": self.list_edges(),
            "stats": self.stats(),
        }

    def upsert_entity(self, entity: CanonicalEntity) -> str:
        """Persist a validated :class:`CanonicalEntity` into the graph."""
        props = entity.model_dump(mode="json")
        return self.upsert_node(
            node_id=entity.id,
            node_type=entity.layer.value,
            name=entity.name,
            properties=props,
        )

    def upsert_relationship(self, relationship: GraphRelationship) -> None:
        """Persist a validated :class:`GraphRelationship` into the graph."""
        props = dict(relationship.properties)
        props["confidence"] = relationship.confidence
        if relationship.evidence:
            props["evidence"] = [item.model_dump(mode="json") for item in relationship.evidence]
        self.upsert_edge(
            source_id=relationship.source_id,
            target_id=relationship.target_id,
            relationship_type=relationship.relationship_type,
            properties=props,
            edge_id=props.get("edge_id"),
        )
