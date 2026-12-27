"""NEXUS Backend Configuration Module.

Defines application runtime settings, database connection parameters,
GitHub API configurations, and security policies using Pydantic Settings
with graceful fallback to environment variables.
"""

import os
from functools import lru_cache
from typing import List
import re
from pydantic import Field

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        """Application settings schema loaded from environment variables via Pydantic Settings."""

        execution_mode: str = Field(default="LOCAL_DEMO", alias="EXECUTION_MODE")
        app_name: str = "NEXUS - Digital Monoculture & Systemic Risk Observatory"
        app_env: str = Field(default="development", alias="APP_ENV")
        debug: bool = Field(default=False, alias="DEBUG")
        log_level: str = Field(default="INFO", alias="LOG_LEVEL")

        # API Server
        api_host: str = Field(default="127.0.0.1", alias="API_HOST")
        api_port: int = Field(default=8000, alias="API_PORT")
        api_prefix: str = Field(default="/api/v1", alias="API_PREFIX")
        cors_origins: List[str] = Field(
            default=["http://localhost:3000", "http://127.0.0.1:3000"],
            alias="CORS_ORIGINS"
        )

        # GitHub API
        github_token: str = Field(default="", alias="GITHUB_TOKEN")
        github_api_url: str = Field(default="https://api.github.com", alias="GITHUB_API_URL")

        # Graph Store Backend ('memory' default via NetworkX, or optional 'neo4j')
        graph_backend: str = Field(default="memory", alias="GRAPH_BACKEND")

        # Neo4j Graph Database (Optional Adapter)
        neo4j_uri: str = Field(default="bolt://localhost:7687", alias="NEO4J_URI")
        neo4j_user: str = Field(default="neo4j", alias="NEO4J_USER")
        neo4j_password: str = Field(default="", alias="NEO4J_PASSWORD")
        neo4j_database: str = Field(default="neo4j", alias="NEO4J_DATABASE")

        # Institutional Identity (OIDC/JWKS; strictly required outside demo modes)
        auth_mode: str = Field(default="demo", alias="AUTH_MODE")
        oidc_issuer: str = Field(default="", alias="OIDC_ISSUER")
        oidc_audience: str = Field(default="", alias="OIDC_AUDIENCE")
        oidc_jwks_uri: str = Field(default="", alias="OIDC_JWKS_URI")

        # Distributed Rate Limiting & Managed Secrets
        rate_limit_backend: str = Field(default="memory", alias="RATE_LIMIT_BACKEND")
        redis_url: str = Field(default="", alias="REDIS_URL")
        secret_provider: str = Field(default="env", alias="SECRET_PROVIDER")
        secrets_dir: str = Field(default="", alias="SECRETS_DIR")
        vault_addr: str = Field(default="", alias="VAULT_ADDR")
        vault_mount: str = Field(default="secret", alias="VAULT_MOUNT")

        # Observability, Logging & Transport Hardening
        log_dir: str = Field(default="", alias="NEXUS_LOG_DIR")
        log_retention_days: int = Field(default=180, alias="NEXUS_LOG_RETENTION_DAYS")
        metrics_token: str = Field(default="", alias="METRICS_TOKEN")
        tls_enabled: bool = Field(default=False, alias="TLS_ENABLED")
        alert_webhook_url: str = Field(default="", alias="ALERT_WEBHOOK_URL")
        otel_endpoint: str = Field(default="", alias="OTEL_EXPORTER_OTLP_ENDPOINT")

        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            extra="ignore"
        )

except ImportError:
    # Graceful fallback when pydantic-settings is not yet installed
    from pydantic import BaseModel

    class Settings(BaseModel):
        """Fallback application settings schema reading directly from environment variables."""

        execution_mode: str = Field(default_factory=lambda: os.getenv("EXECUTION_MODE", "LOCAL_DEMO"))
        app_name: str = "NEXUS - Digital Monoculture & Systemic Risk Observatory"
        app_env: str = Field(default_factory=lambda: os.getenv("APP_ENV", "development"))
        debug: bool = Field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")
        log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

        # API Server
        api_host: str = Field(default_factory=lambda: os.getenv("API_HOST", "127.0.0.1"))
        api_port: int = Field(default_factory=lambda: int(os.getenv("API_PORT", "8000")))
        api_prefix: str = Field(default_factory=lambda: os.getenv("API_PREFIX", "/api/v1"))
        cors_origins: List[str] = Field(
            default=["http://localhost:3000", "http://127.0.0.1:3000"]
        )

        # GitHub API
        github_token: str = Field(default_factory=lambda: os.getenv("GITHUB_TOKEN", ""))
        github_api_url: str = Field(default_factory=lambda: os.getenv("GITHUB_API_URL", "https://api.github.com"))

        # Graph Store Backend ('memory' default via NetworkX, or optional 'neo4j')
        graph_backend: str = Field(default_factory=lambda: os.getenv("GRAPH_BACKEND", "memory"))

        # Neo4j Graph Database (Optional Adapter)
        neo4j_uri: str = Field(default_factory=lambda: os.getenv("NEO4J_URI", "bolt://localhost:7687"))
        neo4j_user: str = Field(default_factory=lambda: os.getenv("NEO4J_USER", "neo4j"))
        neo4j_password: str = Field(default_factory=lambda: os.getenv("NEO4J_PASSWORD", ""))
        neo4j_database: str = Field(default_factory=lambda: os.getenv("NEO4J_DATABASE", "neo4j"))

        # Institutional Identity
        auth_mode: str = Field(default_factory=lambda: os.getenv("AUTH_MODE", "demo"))
        oidc_issuer: str = Field(default_factory=lambda: os.getenv("OIDC_ISSUER", ""))
        oidc_audience: str = Field(default_factory=lambda: os.getenv("OIDC_AUDIENCE", ""))
        oidc_jwks_uri: str = Field(default_factory=lambda: os.getenv("OIDC_JWKS_URI", ""))

        # Distributed Rate Limiting & Managed Secrets
        rate_limit_backend: str = Field(default_factory=lambda: os.getenv("RATE_LIMIT_BACKEND", "memory"))
        redis_url: str = Field(default_factory=lambda: os.getenv("REDIS_URL", ""))
        secret_provider: str = Field(default_factory=lambda: os.getenv("SECRET_PROVIDER", "env"))
        secrets_dir: str = Field(default_factory=lambda: os.getenv("SECRETS_DIR", ""))
        vault_addr: str = Field(default_factory=lambda: os.getenv("VAULT_ADDR", ""))
        vault_mount: str = Field(default_factory=lambda: os.getenv("VAULT_MOUNT", "secret"))

        # Observability, Logging & Transport Hardening
        log_dir: str = Field(default_factory=lambda: os.getenv("NEXUS_LOG_DIR", ""))
        log_retention_days: int = Field(default_factory=lambda: int(os.getenv("NEXUS_LOG_RETENTION_DAYS", "180")))
        metrics_token: str = Field(default_factory=lambda: os.getenv("METRICS_TOKEN", ""))
        tls_enabled: bool = Field(default_factory=lambda: os.getenv("TLS_ENABLED", "false").lower() == "true")
        alert_webhook_url: str = Field(default_factory=lambda: os.getenv("ALERT_WEBHOOK_URL", ""))
        otel_endpoint: str = Field(default_factory=lambda: os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", ""))


def validate_production(settings: Settings) -> Settings:
    """Strict fail-closed configuration validator for staging and production environments."""
    if settings.app_env not in {"staging", "production"}:
        raise ValueError("Expected staging or production APP_ENV")
    if not settings.tls_enabled or settings.execution_mode != "PUBLIC_DEMO":
        raise ValueError("Require TLS and sample-only execution in staging/production")
    if settings.graph_backend != "memory":
        raise ValueError("Only the in-memory deployment profile is supported")
    if settings.debug:
        raise ValueError("DEBUG must be false in staging/production")
    if settings.auth_mode != "oidc":
        raise ValueError("Demo authentication is forbidden in staging/production; set AUTH_MODE=oidc")
    for field_name in ("oidc_issuer", "oidc_audience", "oidc_jwks_uri"):
        if not getattr(settings, field_name):
            raise ValueError(f"{field_name} is required in staging/production")
    for url in (settings.oidc_issuer, settings.oidc_jwks_uri):
        if not url.startswith("https://"):
            raise ValueError("OIDC endpoints must use HTTPS in staging/production")
    if settings.secret_provider not in {"vault", "file"}:
        raise ValueError("Plaintext env secret provider is forbidden in staging/production")
    if settings.secret_provider == "vault" and not settings.vault_addr.startswith("https://"):  # pragma: allowlist secret
        raise ValueError("VAULT_ADDR must use HTTPS in staging/production")
    if settings.secret_provider == "file" and not settings.secrets_dir:  # pragma: allowlist secret
        raise ValueError("SECRETS_DIR is required when SECRET_PROVIDER=file")
    if settings.rate_limit_backend != "redis" or not settings.redis_url.startswith("rediss://"):
        raise ValueError("Distributed Redis rate limiting is required in staging/production")
    if settings.log_retention_days < 180:
        raise ValueError("NEXUS_LOG_RETENTION_DAYS must be >= 180 for institutional environments")
    if not settings.metrics_token or len(settings.metrics_token) < 24:
        raise ValueError("METRICS_TOKEN (>=24 chars) is required in staging/production")
    if settings.graph_backend == "neo4j" and not settings.neo4j_password:
        raise ValueError("Neo4j requires an explicit credential")
    if not settings.cors_origins or "*" in settings.cors_origins:
        raise ValueError("Explicit HTTPS CORS origins required")
    for origin in settings.cors_origins:
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::\d{1,5})?", origin):
            raise ValueError("Only HTTPS CORS origins allowed in staging/production")
    return settings


def validate_demo(settings: Settings) -> Settings:
    if settings.auth_mode not in {"demo", "oidc"} or settings.rate_limit_backend not in {"memory", "redis"}:
        raise ValueError("Unknown identity or rate limit mode")
    if settings.auth_mode == "oidc" and not all((settings.oidc_issuer, settings.oidc_jwks_uri, settings.oidc_audience)):
        raise ValueError("OIDC requires issuer, key endpoint and audience")
    if settings.app_env not in {"development", "test", "demo"}:
        raise ValueError("Only demonstration environments are supported")
    if settings.execution_mode not in {"LOCAL_DEMO", "PUBLIC_DEMO"}:
        raise ValueError("Unknown demo mode")
    if settings.execution_mode == "PUBLIC_DEMO" and (
        settings.debug or settings.graph_backend != "memory"
        or settings.log_level.upper() not in {"INFO", "WARNING", "ERROR"}
    ):
        raise ValueError("Public demo requires restricted logging and memory graph")
    if settings.graph_backend == "neo4j" and not settings.neo4j_password:
        raise ValueError("Neo4j requires an explicit credential")
    for origin in settings.cors_origins:
        if not re.fullmatch(
            r"(?:https://[a-zA-Z0-9.-]+|http://(?:localhost|127\.0\.0\.1|\[::1\]))(?::\d{1,5})?",
            origin,
        ):
            raise ValueError("Expected explicit HTTPS or loopback CORS origin")
    return settings


@lru_cache()
def get_settings() -> Settings:
    """Return a cached singleton instance of application settings."""
    try:
        cfg = Settings()
        if cfg.app_env in {"staging", "production"} and cfg.auth_mode == "oidc":
            return validate_production(cfg)
        return validate_demo(cfg)
    except Exception:
        raise RuntimeError("Invalid or unsupported NEXUS configuration") from None
