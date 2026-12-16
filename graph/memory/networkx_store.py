"""In-memory NetworkX implementation of :class:`graph.base.GraphStore`."""

from collections import deque
from typing import Any, Dict, List, Optional

import networkx as nx

from graph.base import GraphStore


class NetworkXGraphStore(GraphStore):
    """Default zero-infrastructure graph store backed by ``networkx.MultiDiGraph``."""

    backend_name = "networkx"

    def __init__(self) -> None:
        self._graph: nx.MultiDiGraph = nx.MultiDiGraph()
        self._connected: bool = True

    def connect(self) -> None:
        self._connected = True

    def close(self) -> None:
        self._connected = False

    def healthcheck(self) -> Dict[str, Any]:
        counts = self.stats()
        return {
            "backend": self.backend_name,
            "connected": self._connected,
            "node_count": counts["nodes"],
            "edge_count": counts["edges"],
        }

    def clear(self) -> None:
        self._graph.clear()

    def upsert_node(
        self,
        node_id: str,
        node_type: str,
        name: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> str:
        attrs = dict(properties or {})
        attrs["id"] = node_id
        attrs["node_type"] = node_type
        attrs["name"] = name
        if self._graph.has_node(node_id):
            self._graph.nodes[node_id].update(attrs)
        else:
            self._graph.add_node(node_id, **attrs)
        return node_id

    def upsert_edge(
        self,
        source_id: str,
        target_id: str,
        relationship_type: str,
        properties: Optional[Dict[str, Any]] = None,
        edge_id: Optional[str] = None,
    ) -> None:
        if not self._graph.has_node(source_id):
            raise KeyError(f"Source node '{source_id}' does not exist in graph")
        if not self._graph.has_node(target_id):
            raise KeyError(f"Target node '{target_id}' does not exist in graph")

        attrs = dict(properties or {})
        attrs["source_id"] = source_id
        attrs["target_id"] = target_id
        attrs["relationship_type"] = relationship_type
        # ``edge_id`` preserves parallel same-type relationships.  Keep the
        # historical relationship-type fallback for existing callers.
        key = edge_id or attrs.get("edge_id") or relationship_type
        attrs["edge_id"] = key
        self._graph.add_edge(source_id, target_id, key=key, **attrs)

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        if not self._graph.has_node(node_id):
            return None
        return dict(self._graph.nodes[node_id])

    def list_nodes(self, node_type: Optional[str] = None) -> List[Dict[str, Any]]:
        nodes: List[Dict[str, Any]] = []
        for _, data in self._graph.nodes(data=True):
            if node_type is None or data.get("node_type") == node_type:
                nodes.append(dict(data))
        return nodes

    def list_edges(self, relationship_type: Optional[str] = None) -> List[Dict[str, Any]]:
        edges: List[Dict[str, Any]] = []
        for _, _, key, data in self._graph.edges(keys=True, data=True):
            rel_type = data.get("relationship_type", key)
            if relationship_type is None or rel_type == relationship_type:
                edges.append(dict(data))
        return edges

    def get_neighbors(
        self,
        node_id: str,
        direction: str = "out",
        relationship_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not self._graph.has_node(node_id):
            return []
        if direction not in {"out", "in", "both"}:
            raise ValueError(f"Unsupported direction '{direction}'; expected 'out', 'in', or 'both'")

        neighbor_ids: List[str] = []
        seen: set[str] = set()

        if direction in {"out", "both"}:
            for _, target, key, data in self._graph.out_edges(node_id, keys=True, data=True):
                rel = data.get("relationship_type", key)
                if relationship_type is None or rel == relationship_type:
                    if target not in seen:
                        seen.add(target)
                        neighbor_ids.append(target)

        if direction in {"in", "both"}:
            for source, _, key, data in self._graph.in_edges(node_id, keys=True, data=True):
                rel = data.get("relationship_type", key)
                if relationship_type is None or rel == relationship_type:
                    if source not in seen:
                        seen.add(source)
                        neighbor_ids.append(source)

        return [dict(self._graph.nodes[nid]) for nid in neighbor_ids]

    def reverse_reachable(
        self,
        target_id: str,
        max_depth: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        if not self._graph.has_node(target_id):
            return []

        visited: Dict[str, int] = {target_id: 0}
        queue: deque[tuple[str, int]] = deque([(target_id, 0)])
        results: List[Dict[str, Any]] = []

        while queue:
            current_id, depth = queue.popleft()
            if max_depth is not None and depth >= max_depth:
                continue
            for pred_id in self._graph.predecessors(current_id):
                if pred_id in visited:
                    continue
                next_depth = depth + 1
                visited[pred_id] = next_depth
                node_record = dict(self._graph.nodes[pred_id])
                node_record["distance"] = next_depth
                results.append(node_record)
                queue.append((pred_id, next_depth))

        return results

    def stats(self) -> Dict[str, int]:
        return {
            "nodes": self._graph.number_of_nodes(),
            "edges": self._graph.number_of_edges(),
        }

    @property
    def raw_graph(self) -> nx.MultiDiGraph:
        """Expose underlying NetworkX graph for read-only analytical traversals."""
        return self._graph
