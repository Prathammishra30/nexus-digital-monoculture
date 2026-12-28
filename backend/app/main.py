"""NEXUS Core Application Entrypoint.

Initializes FastAPI application instance, configures CORS middleware,
registers API route blueprints, and provides server lifecycle events.
"""

import asyncio
import os
from pathlib import Path
import logging
import sqlite3
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone

import hmac
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from backend.api.cortex import router as cortex_router
from backend.api.accounts import router as account_router
from backend.security.accounts import configure as configure_accounts
from backend.api.gateway import RESPONSES, install, router
from backend.api.institutional import router as institutional_router
from backend.api.mirror import router as mirror_router
from backend.api.oracle import router as oracle_router
from backend.api.router import api_router
from backend.app.config import get_settings
from backend.app.dependencies import close_graph_store, init_graph_store
from backend.app.logging import setup_logging
from backend.observability import TelemetryRegistry
from backend.security.identity import JWKSVerifier, OIDCConfig
from backend.security.ratelimit import create_rate_limiter

settings = get_settings()
setup_logging(log_level=settings.log_level, app_env=settings.app_env, log_dir=settings.log_dir)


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
    if getattr(app.state, "oidc_verifier", None) is not None:
        from backend.security.payloads import load_data_key
        from backend.services.tenant_store import TenantStore

        app.state.tenant_store = TenantStore(
            Path(os.getenv("NEXUS_STATE_DIR", ".nexus")) / "institutional.sqlite3", key=load_data_key()
        )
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
        tenant_store = getattr(app.state, "tenant_store", None)
        if tenant_store is not None:
            tenant_store.close()


app = FastAPI(
    title=settings.app_name,
    description="Observatory measuring digital monoculture and systemic fragility across software ecosystems.",
    version="0.1.0",
    lifespan=lifespan,
    openapi_url="/openapi.json" if settings.execution_mode == "LOCAL_DEMO" else None,
    docs_url="/docs" if settings.execution_mode == "LOCAL_DEMO" else None,
    redoc_url="/redoc" if settings.execution_mode == "LOCAL_DEMO" else None,
)

# Configure Cross-Origin Resource Sharing (CORS)
if "*" in settings.cors_origins:
    raise ValueError("Explicit CORS origins required")
# Wrap the gateway so allowed browser origins can read even early 413/429
# responses. Preflight is handled by CORS before the gateway processes requests.
install(app, settings.execution_mode)
app.state.accounts = configure_accounts(settings)
if app.state.accounts:
    app.state.account_prefix = settings.api_prefix
    app.include_router(account_router, prefix=settings.api_prefix, responses=RESPONSES)
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=app.state.accounts is not None,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )

app.state.telemetry = TelemetryRegistry()
app.state.identity_quota = create_rate_limiter(
    settings.rate_limit_backend, redis_url=settings.redis_url, fail_closed=True
)
if settings.rate_limit_backend == "redis":
    app.state.shared_quota = app.state.identity_quota
app.state.metrics_token = settings.metrics_token
app.state.tls_enabled = settings.tls_enabled
if settings.auth_mode == "oidc" and settings.oidc_issuer and settings.oidc_jwks_uri:
    app.state.oidc_verifier = JWKSVerifier(
        OIDCConfig(
            issuer=settings.oidc_issuer,
            audience=settings.oidc_audience,
            jwks_uri=settings.oidc_jwks_uri,
            allow_loopback_http=settings.app_env in {"development", "test"},
        )
    )

# Register aggregated API routes under configured prefix (default: /api/v1)
if settings.execution_mode == "LOCAL_DEMO" or settings.auth_mode == "oidc":
    app.include_router(institutional_router, prefix=settings.api_prefix, responses=RESPONSES)


def ai_login(request: Request):
    """Trusted login proxy injects an OIDC token separate from the dataset bearer."""
    from fastapi.security import HTTPAuthorizationCredentials
    from backend.api.institutional import current_principal
    from backend.security.identity import AuthError, authorize
    token = request.headers.get("X-Nexus-Identity")
    if not token or getattr(request.app.state, "oidc_verifier", None) is None:
        raise HTTPException(401)
    principal = current_principal(request, HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))
    try:
        authorize(principal, "investigation:read")
    except AuthError:
        raise HTTPException(403) from None


ai_guards = [Depends(ai_login)] if (
    settings.app_env in {"production", "staging"} or settings.execution_mode == "PUBLIC_DEMO"
) else []
app.include_router(oracle_router, dependencies=ai_guards, prefix=settings.api_prefix, responses=RESPONSES)
app.include_router(mirror_router, dependencies=ai_guards, prefix=settings.api_prefix, responses=RESPONSES)
app.include_router(cortex_router, dependencies=ai_guards, prefix=settings.api_prefix, responses=RESPONSES)
app.include_router(router, prefix=settings.api_prefix, responses=RESPONSES)
if settings.execution_mode == "LOCAL_DEMO":
    app.include_router(api_router, dependencies=ai_guards, prefix=settings.api_prefix, responses=RESPONSES)


@app.get("/", tags=["Health"])
async def root():
    """Observatory root endpoint."""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "status": "operational",
        **({"docs": "/docs"} if settings.execution_mode == "LOCAL_DEMO" else {}),
        "api_prefix": settings.api_prefix,
    }


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint for container probes."""
    if settings.execution_mode != "LOCAL_DEMO":
        return {"status": "healthy"}
    store = getattr(app.state, "graph_store", None) or init_graph_store(settings)
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": settings.app_env,
        "graph": store.healthcheck(),
    }


@app.get("/metrics", tags=["Observability"], response_class=PlainTextResponse)
def metrics_endpoint(request: Request, authorization: str | None = Header(default=None)):
    """Prometheus text exposition endpoint (restricted to token or local development loopback)."""
    expected = getattr(app.state, "metrics_token", "")
    if expected:
        presented = ""
        if authorization and authorization.lower().startswith("bearer "):
            presented = authorization[7:].strip()
        if not hmac.compare_digest(presented, expected):
            raise HTTPException(403, "Metrics access denied")
    else:
        host = request.client.host if request.client else ""
        if settings.execution_mode != "LOCAL_DEMO" or host not in {"127.0.0.1", "::1", "testclient"}:
            raise HTTPException(403, "Metrics access denied")
    telemetry = getattr(app.state, "telemetry", None)
    if telemetry is None:
        return PlainTextResponse("")
    telemetry.record_sessions(len(app.state.gateway.sessions))
    return PlainTextResponse(
        telemetry.render_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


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
