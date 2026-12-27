"""Pluggable rate limiting: local multi-scope sliding window and Redis RESP2 backend."""

from __future__ import annotations

import socket
import ssl
import time
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from threading import Lock
from urllib.parse import urlparse


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    retry_after: int = 0
    scope: str = "ok"


class RateLimiterBackend(ABC):
    backend_name: str = "abstract"

    @abstractmethod
    def enter(
        self,
        *,
        peer: str | None = None,
        tenant_id: str | None = None,
        principal_id: str | None = None,
        operation: str = "",
    ) -> RateLimitDecision:
        """Attempt to admit a request."""

    def consume(self, **scope) -> bool:
        """Charge one request. The gateway separately holds its concurrency slot."""
        decision = self.enter(**scope)
        if decision.allowed:
            self.leave()
        return decision.allowed

    @abstractmethod
    def leave(self) -> None:
        """Release an in-flight concurrency slot."""


class LocalSlidingWindowLimiter(RateLimiterBackend):
    """Single-process rolling 60s window covering global, peer, tenant, principal, and op quotas."""

    backend_name = "memory"

    def __init__(
        self,
        *,
        global_rpm: int = 240,
        max_active: int = 4,
        per_peer_rpm: int = 240,
        per_tenant_rpm: int = 120,
        per_principal_rpm: int = 60,
        per_op_rpm: int = 30,
        window_seconds: float = 60.0,
    ) -> None:
        self.global_rpm = global_rpm
        self.max_active = max_active
        self.per_peer_rpm = per_peer_rpm
        self.per_tenant_rpm = per_tenant_rpm
        self.per_principal_rpm = per_principal_rpm
        self.per_op_rpm = per_op_rpm
        self.window_seconds = window_seconds
        self.recent: deque[tuple[float, str | None, str | None, str | None, str]] = deque()
        self.active = 0
        self.lock = Lock()

    def enter(
        self,
        *,
        peer: str | None = None,
        tenant_id: str | None = None,
        principal_id: str | None = None,
        operation: str = "",
    ) -> RateLimitDecision:
        with self.lock:
            now = time.monotonic()
            cutoff = now - self.window_seconds
            while self.recent and self.recent[0][0] < cutoff:
                self.recent.popleft()
            if self.active >= self.max_active:
                return RateLimitDecision(False, int(self.window_seconds), "concurrency")
            if len(self.recent) >= self.global_rpm:
                return RateLimitDecision(False, int(self.window_seconds), "global")
            if peer is not None:
                peer_hits = [op for _, h, _, _, op in self.recent if h == peer]
                if len(peer_hits) >= self.per_peer_rpm:
                    return RateLimitDecision(False, int(self.window_seconds), "peer")
                if operation and peer_hits.count(operation) >= self.per_op_rpm:
                    return RateLimitDecision(False, int(self.window_seconds), "operation")
            if tenant_id is not None:
                tenant_hits = sum(1 for _, _, t, _, _ in self.recent if t == tenant_id)
                if tenant_hits >= self.per_tenant_rpm:
                    return RateLimitDecision(False, int(self.window_seconds), "tenant")
            if principal_id is not None:
                principal_hits = sum(1 for _, _, _, p, _ in self.recent if p == principal_id)
                if principal_hits >= self.per_principal_rpm:
                    return RateLimitDecision(False, int(self.window_seconds), "principal")
            self.recent.append((now, peer, tenant_id, principal_id, operation))
            self.active += 1
            return RateLimitDecision(True, 0, "ok")

    def leave(self) -> None:
        with self.lock:
            self.active = max(0, self.active - 1)


def _resp_encode(*parts: str) -> bytes:
    out = [f"*{len(parts)}\r\n".encode("ascii")]
    for part in parts:
        raw = part.encode("utf-8")
        out.append(f"${len(raw)}\r\n".encode("ascii") + raw + b"\r\n")
    return b"".join(out)


def _resp_read_line(sock: socket.socket, buf: bytearray) -> bytes:
    while b"\r\n" not in buf:
        chunk = sock.recv(4096)
        if not chunk:
            raise ConnectionError("Redis connection closed")
        buf.extend(chunk)
    idx = buf.index(b"\r\n")
    line = bytes(buf[:idx])
    del buf[: idx + 2]
    return line


def _resp_read_value(sock: socket.socket, buf: bytearray):
    line = _resp_read_line(sock, buf)
    if not line:
        raise ConnectionError("Empty RESP response")
    prefix, body = line[:1], line[1:]
    if prefix == b"+":
        return body.decode("utf-8", errors="replace")
    if prefix == b":":
        return int(body)
    if prefix == b"-":
        raise RuntimeError(body.decode("utf-8", errors="replace"))
    if prefix == b"$":
        size = int(body)
        if size == -1:
            return None
        while len(buf) < size + 2:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError("Truncated RESP bulk string")
            buf.extend(chunk)
        val = bytes(buf[:size])
        del buf[: size + 2]
        return val.decode("utf-8", errors="replace")
    raise RuntimeError("Unsupported RESP frame")


class RedisRateLimiter(RateLimiterBackend):
    """Minimal dependency-free Redis RESP2 rate limiter supporting atomic fixed-window quotas.

    Designed for multi-replica staging/production deployments without adding ``redis-py``.
    """

    backend_name = "redis"

    def __init__(
        self,
        redis_url: str,
        *,
        per_peer_rpm: int = 240,
        per_tenant_rpm: int = 120,
        per_principal_rpm: int = 60,
        per_op_rpm: int = 30,
        window_seconds: int = 60,
        timeout_seconds: float = 1.5,
        fail_closed: bool = True,
    ) -> None:
        parsed = urlparse(redis_url)
        if parsed.scheme not in {"redis", "rediss"} or not parsed.hostname:
            raise ValueError("redis_url must use redis:// or rediss://")
        self.host = parsed.hostname
        self.port = parsed.port or 6379
        self.use_tls = parsed.scheme == "rediss"
        self.password = parsed.password
        self.per_peer_rpm = per_peer_rpm
        self.per_tenant_rpm = per_tenant_rpm
        self.per_principal_rpm = per_principal_rpm
        self.per_op_rpm = per_op_rpm
        self.window_seconds = window_seconds
        self.timeout_seconds = timeout_seconds
        self.fail_closed = fail_closed
        self._active = 0
        self._lock = Lock()

    def _increment(self, key: str, limit: int) -> bool:
        bucket = int(time.time() // self.window_seconds)
        full_key = f"nexus:rl:{key}:{bucket}"
        script = (
            "local c = redis.call('INCR', KEYS[1]); "
            "if c == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]); end; "
            "return c;"
        )
        raw_sock = socket.create_connection((self.host, self.port), timeout=self.timeout_seconds)
        sock = (
            ssl.create_default_context().wrap_socket(raw_sock, server_hostname=self.host)
            if self.use_tls
            else raw_sock
        )
        buf = bytearray()
        try:
            sock.settimeout(self.timeout_seconds)
            if self.password:
                sock.sendall(_resp_encode("AUTH", self.password))
                _resp_read_value(sock, buf)
            sock.sendall(_resp_encode("EVAL", script, "1", full_key, str(self.window_seconds + 5)))
            count = int(_resp_read_value(sock, buf))
            return count <= limit
        finally:
            sock.close()

    def enter(
        self,
        *,
        peer: str | None = None,
        tenant_id: str | None = None,
        principal_id: str | None = None,
        operation: str = "",
    ) -> RateLimitDecision:
        checks: list[tuple[str, str, int]] = []
        if peer is not None:
            checks.append(("peer", f"peer:{peer}", self.per_peer_rpm))
            if operation:
                checks.append(("operation", f"op:{peer}:{operation}", self.per_op_rpm))
        if tenant_id is not None:
            checks.append(("tenant", f"tenant:{tenant_id}", self.per_tenant_rpm))
        if principal_id is not None:
            checks.append(("principal", f"principal:{principal_id}", self.per_principal_rpm))
        try:
            for scope, key, limit in checks:
                if not self._increment(key, limit):
                    return RateLimitDecision(False, self.window_seconds, scope)
        except Exception:
            if self.fail_closed:
                return RateLimitDecision(False, 30, "redis_unavailable")
            return RateLimitDecision(True, 0, "degraded_allow")
        with self._lock:
            self._active += 1
        return RateLimitDecision(True, 0, "ok")

    def leave(self) -> None:
        with self._lock:
            self._active = max(0, self._active - 1)


def create_rate_limiter(
    backend: str = "memory",
    *,
    redis_url: str = "",
    per_peer_rpm: int = 240,
    per_tenant_rpm: int = 120,
    per_principal_rpm: int = 60,
    fail_closed: bool = True,
) -> RateLimiterBackend:
    if (backend or "memory").strip().lower() == "redis":
        return RedisRateLimiter(
            redis_url,
            per_peer_rpm=per_peer_rpm,
            per_tenant_rpm=per_tenant_rpm,
            per_principal_rpm=per_principal_rpm,
            fail_closed=fail_closed,
        )
    return LocalSlidingWindowLimiter(
        per_peer_rpm=per_peer_rpm,
        per_tenant_rpm=per_tenant_rpm,
        per_principal_rpm=per_principal_rpm,
    )
