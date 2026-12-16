"""Optional Neo4j adapter implementing :class:`graph.base.GraphStore`."""

import json
import re
from typing import Any, Dict, List, Optional

from graph.base import GraphStore
from graph.neo4j.client import Neo4jClient

_SAFE_REL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _serialize_props(props: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Flatten nested values to JSON strings so Neo4j property types stay valid."""
    clean: Dict[str, Any] = {}
    for key, value in (props or {}).items():
        if value is None or isinstance(value, (str, int, float, bool)):
            clean[key] = value
        elif isinstance(value, list) and all(isinstance(v, (str, int, float, bool)) for v in value):
            clean[key] = value
        else:
            clean[key] = json.dumps(value, default=str)
    return clean


class Neo4jGraphStore(GraphStore):
    """Neo4j-backed implementation of :class:`graph.base.GraphStore`."""

    backend_name = "neo4j"

    def __init__(self, client: Optional[Neo4jClient] = None, **client_kwargs: Any) -> None:
        self.client = client or Neo4jClient(**client_kwargs)

    def connect(self) -> None:
        self.client.connect()

    def close(self) -> None:
        self.client.close()

    def healthcheck(self) -> Dict[str, Any]:
        connected = self.client.verify_connectivity()
        counts = self.stats() if connected else {"nodes": 0, "edges": 0}
        return {
            "backend": self.backend_name,
            "driver_installed": self.client.driver_available,
            "connected": connected,
            "node_count": counts["nodes"],
            "edge_count": counts["edges"],
        }

    def clear(self) -> None:
        self.client.execute_query("MATCH (n:NexusNode) DETACH DELETE n")

    def upsert_node(
        self,
        node_id: str,
        node_type: str,
        name: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> str:
        props = _serialize_props(properties)
        props["id"] = node_id
        props["node_type"] = node_type
        props["name"] = name
        self.client.execute_query(
            """
            MERGE (n:NexusNode {id: $id})
            SET n += $props
            """,
            {"id": node_id, "props": props},
        )
        return node_id

    def upsert_edge(
        self,
        source_id: str,
        target_id: str,
        relationship_type: str,
        properties: Optional[Dict[str, Any]] = None,
        edge_id: Optional[str] = None,
    ) -> None:
        if not _SAFE_REL_RE.match(relationship_type):
            raise ValueError(f"Invalid relationship type '{relationship_type}'")
        props = _serialize_props(properties)
        props["source_id"] = source_id
        props["target_id"] = target_id
        props["relationship_type"] = relationship_type
        if edge_id:
            props["edge_id"] = edge_id
        merge_pattern = (
            f"MERGE (a)-[r:{relationship_type} {{edge_id: $edge_id}}]->(b)"
            if edge_id
            else f"MERGE (a)-[r:{relationship_type}]->(b)"
        )
        records = self.client.execute_query(
            f"""
            MATCH (a:NexusNode {{id: $source_id}}), (b:NexusNode {{id: $target_id}})
            {merge_pattern}
            SET r += $props
            RETURN elementId(r) AS rel_id
            """,
            {
                "source_id": source_id,
                "target_id": target_id,
                "edge_id": edge_id,
                "props": props,
            },
        )
        if not records:
            raise KeyError(
                f"Both source '{source_id}' and target '{target_id}' must exist before creating edge"
            )

    def get_node(self, node_id: str) -> Optional[Dict[str, Any]]:
        records = self.client.execute_query(
            "MATCH (n:NexusNode {id: $id}) RETURN properties(n) AS node",
            {"id": node_id},
        )
        return records[0]["node"] if records else None

    def list_nodes(self, node_type: Optional[str] = None) -> List[Dict[str, Any]]:
        if node_type is None:
            records = self.client.execute_query("MATCH (n:NexusNode) RETURN properties(n) AS node")
        else:
            records = self.client.execute_query(
                "MATCH (n:NexusNode {node_type: $node_type}) RETURN properties(n) AS node",
                {"node_type": node_type},
            )
        return [record["node"] for record in records]

    def list_edges(self, relationship_type: Optional[str] = None) -> List[Dict[str, Any]]:
        if relationship_type is None:
            records = self.client.execute_query(
                "MATCH (a:NexusNode)-[r]->(b:NexusNode) "
                "RETURN properties(r) AS edge, type(r) AS rel_type, a.id AS source_id, b.id AS target_id"
            )
        else:
            if not _SAFE_REL_RE.match(relationship_type):
                raise ValueError(f"Invalid relationship type '{relationship_type}'")
            records = self.client.execute_query(
                f"MATCH (a:NexusNode)-[r:{relationship_type}]->(b:NexusNode) "
                "RETURN properties(r) AS edge, type(r) AS rel_type, a.id AS source_id, b.id AS target_id"
            )
        edges: List[Dict[str, Any]] = []
        for record in records:
            edge = dict(record.get("edge") or {})
            edge.setdefault("source_id", record["source_id"])
            edge.setdefault("target_id", record["target_id"])
            edge.setdefault("relationship_type", record["rel_type"])
            edges.append(edge)
        return edges

    def get_neighbors(
        self,
        node_id: str,
        direction: str = "out",
        relationship_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if direction not in {"out", "in", "both"}:
            raise ValueError(f"Unsupported direction '{direction}'; expected 'out', 'in', or 'both'")
        rel_clause = ""
        if relationship_type is not None:
            if not _SAFE_REL_RE.match(relationship_type):
                raise ValueError(f"Invalid relationship type '{relationship_type}'")
            rel_clause = f":{relationship_type}"

        if direction == "out":
            pattern = f"(n:NexusNode {{id: $id}})-[r{rel_clause}]->(m:NexusNode)"
        elif direction == "in":
            pattern = f"(n:NexusNode {{id: $id}})<-[r{rel_clause}]-(m:NexusNode)"
        else:
            pattern = f"(n:NexusNode {{id: $id}})-[r{rel_clause}]-(m:NexusNode)"

        records = self.client.execute_query(
            f"MATCH {pattern} RETURN DISTINCT properties(m) AS node",
            {"id": node_id},
        )
        return [record["node"] for record in records]

    def reverse_reachable(
        self,
        target_id: str,
        max_depth: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        depth_bound = f"*1..{max_depth}" if max_depth is not None else "*1.."
        records = self.client.execute_query(
            f"MATCH p = (src:NexusNode)-[{depth_bound}]->(dst:NexusNode {{id: $id}}) "
            "WHERE src.id <> $id "
            "WITH src, min(length(p)) AS distance "
            "RETURN properties(src) AS node, distance",
            {"id": target_id},
        )
        results: List[Dict[str, Any]] = []
        for record in records:
            node = dict(record["node"])
            node["distance"] = record["distance"]
            results.append(node)
        return results

    def stats(self) -> Dict[str, int]:
        node_rows = self.client.execute_query("MATCH (n:NexusNode) RETURN count(n) AS count")
        edge_rows = self.client.execute_query("MATCH (:NexusNode)-[r]->(:NexusNode) RETURN count(r) AS count")
        return {
            "nodes": int(node_rows[0]["count"]) if node_rows else 0,
            "edges": int(edge_rows[0]["count"]) if edge_rows else 0,
        }
