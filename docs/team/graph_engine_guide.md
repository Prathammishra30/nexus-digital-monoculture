# Graph Engine Guide

**What:** GraphStore abstraction (default in-memory NetworkX, optional Neo4j adapter), schema, indexes, and canonical relationship persistence.

**Input:** `CanonicalEntity` and `GraphRelationship`. **Output:** persisted nodes/edges or explicit adapter errors. The graph layer does not invent entities.

Own `graph/` and Cypher schema files. Do not place risk formulas or API response formatting here. Default local execution uses `NetworkXGraphStore`; validate Cypher with Neo4j during integration testing when available.
