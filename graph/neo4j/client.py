"""NEXUS Neo4j Client.

Handles Neo4j driver lifecycle, connection validation, and transactional Cypher queries.
The ``neo4j`` package is optional at runtime; when not installed, the client
reports unavailability without crashing imports.
"""

from typing import Any, Dict, List, Optional
import logging

try:
    from neo4j import GraphDatabase
except ImportError:
    GraphDatabase = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class Neo4jClient:
    """Wrapper managing Neo4j connection pool and Cypher executions."""

    def __init__(
        self,
        uri: str = "bolt://localhost:7687",
        user: str = "neo4j",
        password: str = "nexus_secure_password",
        database: str = "neo4j",
    ) -> None:
        self.uri = uri
        self.user = user
        self.password = password
        self.database = database
        self._driver: Optional[Any] = None

    @property
    def driver_available(self) -> bool:
        return GraphDatabase is not None

    def connect(self) -> None:
        """Establish connection driver pool to Neo4j instance."""
        if GraphDatabase is None:
            logger.warning("neo4j driver package is not installed; Neo4j adapter unavailable.")
            return

        try:
            self._driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password),
            )
        except Exception as exc:
            logger.error("Failed to connect to Neo4j at %s: %s", self.uri, exc)
            self._driver = None

    def close(self) -> None:
        """Close driver connection pool."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> bool:
        """Check if Neo4j database is accessible and credentials are valid."""
        if self._driver is None:
            return False
        try:
            self._driver.verify_connectivity()
            return True
        except Exception as exc:
            logger.warning("Neo4j connectivity check failed: %s", exc)
            return False

    def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Execute a Cypher read/write query and return records as dictionaries."""
        if self._driver is None:
            raise RuntimeError("Neo4j driver is not connected.")

        with self._driver.session(database=self.database) as session:
            result = session.run(query, parameters or {})
            return [dict(record) for record in result]
