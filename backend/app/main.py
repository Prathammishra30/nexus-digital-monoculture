"""NEXUS Core Application Entrypoint.

Initializes FastAPI application instance, configures CORS middleware,
registers API route blueprints, and provides server lifecycle events.
"""

import asyncio
import logging
import sqlite3
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.cortex import router as cortex_router
from backend.api.gateway import RESPONSES, install, router
from backend.api.mirror import router as mirror_router
from backend.api.oracle import router as oracle_router
from backend.api.router import api_router
from backend.app.config import get_settings
from backend.app.dependencies import close_graph_store, init_graph_store
from backend.app.logging import setup_logging

settings = get_settings()
setup_logging(log_level=settings.log_level, app_env=settings.app_env)


async def expire_sessions(app):
    while True:
        await asyncio.sleep(60)
        try:
            await asyncio.to_thread(app.state.gateway.sweep)
        except sqlite3.Error:
            logging.getLogger("nexus.storage").warning("Session cleanup unavailable")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager to handle startup and shutdown routines."""
    app.state.graph_store = init_graph_store(settings)
    cleanup = asyncio.create_task(expire_sessions(app))
    try:
        yield
    finally:
        cleanup.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup
        close_graph_store()
        if app.state.gateway.ledger:
            app.state.gateway.ledger.close()
        if app.state.gateway.ledger:
            app.state.gateway.ledger.close()


app = FastAPI(
    title=settings.app_name,
    description="Observatory measuring digital monoculture and systemic fragility across software ecosystems.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.execution_mode == "LOCAL_DEMO" else None,
    redoc_url="/redoc" if settings.execution_mode == "LOCAL_DEMO" else None,
)

# Configure Cross-Origin Resource Sharing (CORS)
if "*" in settings.cors_origins:
    raise ValueError("Explicit CORS origins required")
# Wrap the gateway so allowed browser origins can read even early 413/429
# responses. Preflight is handled by CORS before the gateway processes requests.
install(app, settings.execution_mode)
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )

# Register aggregated API routes under configured prefix (default: /api/v1)
app.include_router(oracle_router, prefix=settings.api_prefix, responses=RESPONSES)
app.include_router(mirror_router, prefix=settings.api_prefix, responses=RESPONSES)
app.include_router(cortex_router, prefix=settings.api_prefix, responses=RESPONSES)
app.include_router(router, prefix=settings.api_prefix, responses=RESPONSES)
if settings.execution_mode == "LOCAL_DEMO":
    app.include_router(api_router, prefix=settings.api_prefix, responses=RESPONSES)


@app.get("/", tags=["Health"])
async def root():
    """Observatory root endpoint."""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "status": "operational",
        "docs": "/docs",
        "api_prefix": settings.api_prefix,
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint for container probes."""
    store = getattr(app.state, "graph_store", None) or init_graph_store(settings)
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": settings.app_env,
        "graph": store.healthcheck(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        access_log=False,
        proxy_headers=False,
    )
