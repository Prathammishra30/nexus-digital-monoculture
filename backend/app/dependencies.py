"""NEXUS FastAPI Dependencies.

Provides shared dependency injection providers for graph storage,
service layer instances, and request contexts.
"""

from typing import Optional
from fastapi import Depends

from backend.app.config import Settings, get_settings
from backend.services.dependency_service import DependencyService
from backend.services.graph_service import GraphService
from backend.services.repository_service import RepositoryService
from backend.services.risk_service import RiskService
from graph import GraphStore, create_graph_store

_graph_store_singleton: Optional[GraphStore] = None


def get_app_settings() -> Settings:
    """Inject application settings into route handlers."""
    return get_settings()


def init_graph_store(settings: Optional[Settings] = None) -> GraphStore:
    """Initialize and connect the singleton graph store (NetworkX by default)."""
    global _graph_store_singleton
    cfg = settings or get_settings()
    if _graph_store_singleton is None:
        kwargs = {}
        if cfg.graph_backend.lower() == "neo4j":
            kwargs = {
                "uri": cfg.neo4j_uri,
                "user": cfg.neo4j_user,
                "password": cfg.neo4j_password,
                "database": cfg.neo4j_database,
            }
        _graph_store_singleton = create_graph_store(cfg.graph_backend, **kwargs)
        _graph_store_singleton.connect()
    return _graph_store_singleton


def close_graph_store() -> None:
    """Close and reset the singleton graph store."""
    global _graph_store_singleton
    if _graph_store_singleton is not None:
        _graph_store_singleton.close()
        _graph_store_singleton = None


def get_graph_store(settings: Settings = Depends(get_app_settings)) -> GraphStore:
    """Provide the active GraphStore instance (in-memory NetworkX by default)."""
    return init_graph_store(settings)


def get_graph_client(settings: Settings = Depends(get_app_settings)) -> GraphStore:
    """Backward-compatible alias for ``get_graph_store``."""
    return init_graph_store(settings)


def get_graph_service(store: GraphStore = Depends(get_graph_store)) -> GraphService:
    """Dependency provider for GraphService."""
    return GraphService(graph_store=store)


def get_repository_service(store: GraphStore = Depends(get_graph_store)) -> RepositoryService:
    """Dependency provider for RepositoryService."""
    return RepositoryService(graph_client=store)


def get_dependency_service(store: GraphStore = Depends(get_graph_store)) -> DependencyService:
    """Dependency provider for DependencyService."""
    return DependencyService(graph_client=store)


def get_risk_service(store: GraphStore = Depends(get_graph_store)) -> RiskService:
    """Dependency provider for RiskService."""
    return RiskService(graph_client=store)
