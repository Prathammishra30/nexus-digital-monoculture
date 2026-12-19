"""Managed secret provider abstraction with Vault KV v2, mounted files, and env fallback."""

from __future__ import annotations

import os
import re
import threading
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import httpx

_SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")
_PLACEHOLDER_MARKERS = ("your_", "changeme", "replace_me", "example_secret", "nexus_secure_password")


class SecretError(RuntimeError):
    """Raised when a secret cannot be safely retrieved (never embeds secret values)."""


class SecretProvider(ABC):
    provider_name: str = "abstract"

    @abstractmethod
    def get(self, name: str) -> str:
        """Return secret value for ``name`` or raise :class:`SecretError`."""


class EnvSecretProvider(SecretProvider):
    """Development/demo-only environment variable reader."""

    provider_name = "env"

    def __init__(self, *, strict: bool = False) -> None:
        self.strict = strict

    def get(self, name: str) -> str:
        if not _SAFE_NAME.match(name):
            raise SecretError("Invalid secret identifier")
        value = os.getenv(name, "")
        if not value:
            raise SecretError(f"Secret '{name}' not configured")
        if self.strict and any(marker in value.lower() for marker in _PLACEHOLDER_MARKERS):
            raise SecretError(f"Secret '{name}' contains a disallowed placeholder value")
        return value


class FileMountSecretProvider(SecretProvider):
    """Reads secrets mounted by Kubernetes / Docker secrets (refuses symlinks & traversal)."""

    provider_name = "file"

    def __init__(self, directory: str | Path, *, max_bytes: int = 65536) -> None:
        self.directory = Path(directory).resolve()
        self.max_bytes = max_bytes

    def get(self, name: str) -> str:
        if not _SAFE_NAME.match(name) or ".." in name:
            raise SecretError("Invalid secret identifier")
        candidate = self.directory / name
        if candidate.is_symlink() or not candidate.is_file():
            raise SecretError(f"Secret file '{name}' unavailable")
        resolved = candidate.resolve()
        if self.directory not in resolved.parents:
            raise SecretError("Secret path escapes configured directory")
        if resolved.stat().st_size > self.max_bytes:
            raise SecretError(f"Secret file '{name}' exceeds size limit")
        value = resolved.read_text(encoding="utf-8").strip()
        if not value:
            raise SecretError(f"Secret file '{name}' is empty")
        return value


class HttpVaultSecretProvider(SecretProvider):
    """Vault KV v2 HTTP provider with TLS enforcement, TTL caching, and rotation refresh."""

    provider_name = "vault"

    def __init__(
        self,
        addr: str,
        token: str,
        *,
        mount: str = "secret",
        ttl_seconds: int = 300,
        allow_loopback_http: bool = False,
        clock: Callable[[], float] | None = None,
    ) -> None:
        parsed = urlparse(addr)
        is_https = parsed.scheme == "https" and bool(parsed.hostname)
        is_loopback = (
            allow_loopback_http
            and parsed.scheme == "http"
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        )
        if not (is_https or is_loopback):
            raise ValueError("Vault address must use HTTPS")
        if not token:
            raise ValueError("Vault token is required")
        self.addr = addr.rstrip("/")
        self._token = token
        self.mount = mount.strip("/")
        self.ttl_seconds = ttl_seconds
        self._clock = clock or time.time
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[str, float]] = {}

    def get(self, name: str) -> str:
        if not _SAFE_NAME.match(name) or ".." in name:
            raise SecretError("Invalid secret identifier")
        now = self._clock()
        with self._lock:
            cached = self._cache.get(name)
            if cached and now < cached[1]:
                return cached[0]
        url = f"{self.addr}/v1/{self.mount}/data/{name}"
        try:
            with httpx.Client(timeout=3.0, follow_redirects=False) as client:
                response = client.get(url, headers={"X-Vault-Token": self._token})
                response.raise_for_status()
                body = response.json()
            value = body["data"]["data"]["value"]
            if not isinstance(value, str) or not value:
                raise SecretError(f"Vault secret '{name}' missing string value")
        except SecretError:
            raise
        except Exception as exc:
            raise SecretError(f"Vault lookup failed for '{name}' ({type(exc).__name__})") from None
        with self._lock:
            self._cache[name] = (value, now + self.ttl_seconds)
        return value

    def invalidate(self, name: str | None = None) -> None:
        with self._lock:
            if name is None:
                self._cache.clear()
            else:
                self._cache.pop(name, None)


def build_secret_provider(
    provider: str = "env",
    *,
    secrets_dir: str = "",
    vault_addr: str = "",
    vault_token: str = "",
    vault_mount: str = "secret",
    strict: bool = False,
    allow_loopback_http: bool = False,
) -> SecretProvider:
    kind = (provider or "env").strip().lower()
    if kind == "env":
        if strict:
            return EnvSecretProvider(strict=True)
        return EnvSecretProvider(strict=False)
    if kind == "file":
        if not secrets_dir:
            raise ValueError("SECRETS_DIR is required for file secret provider")
        return FileMountSecretProvider(secrets_dir)
    if kind == "vault":
        return HttpVaultSecretProvider(
            vault_addr,
            vault_token,
            mount=vault_mount,
            allow_loopback_http=allow_loopback_http,
        )
    raise ValueError(f"Unsupported secret provider: {provider}")
