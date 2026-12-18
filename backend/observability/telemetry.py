"""Low-cardinality Prometheus metrics, optional loopback OTel hook, and alert evaluator."""

from __future__ import annotations

import json
import os
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

LATENCY_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


def _prom_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


class TelemetryRegistry:
    """Thread-safe bounded-cardinality metrics store rendering Prometheus text format 0.0.4."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.http_requests: Counter[tuple[str, str, str]] = Counter()
        self.http_latency_sum: dict[tuple[str, str], float] = defaultdict(float)
        self.http_latency_count: Counter[tuple[str, str]] = Counter()
        self.http_latency_buckets: dict[tuple[str, str], list[int]] = defaultdict(
            lambda: [0] * len(LATENCY_BUCKETS)
        )
        self.rate_limit_rejected: Counter[str] = Counter()
        self.auth_denied: Counter[str] = Counter()
        self.ai_investigations: Counter[tuple[str, str]] = Counter()
        self.ai_duration_sum: float = 0.0
        self.ai_duration_count: int = 0
        self.agent_tool_calls: Counter[tuple[str, str, str]] = Counter()
        self.provider_failures: Counter[tuple[str, str]] = Counter()
        self.db_ready: int = 1
        self.db_latency_ms: float = 0.0
        self.active_sessions: int = 0

    def record_http(self, method: str, route: str, status: int, duration_seconds: float) -> None:
        safe_method = method if method in {"GET", "POST", "DELETE", "OPTIONS", "HEAD"} else "OTHER"
        safe_route = route if route.startswith("/") or route == "unmatched" else "unmatched"
        status_class = f"{status // 100}xx"
        dur = max(0.0, float(duration_seconds))
        with self._lock:
            self.http_requests[(safe_method, safe_route, str(status))] += 1
            if status in {401, 403}:
                self.auth_denied[str(status)] += 1
            if status == 429:
                self.rate_limit_rejected[status_class] += 1
            key = (safe_method, safe_route)
            self.http_latency_sum[key] += dur
            self.http_latency_count[key] += 1
            buckets = self.http_latency_buckets[key]
            for idx, bound in enumerate(LATENCY_BUCKETS):
                if dur <= bound:
                    buckets[idx] += 1

    def record_rate_limit(self, scope: str) -> None:
        with self._lock:
            self.rate_limit_rejected[scope[:32]] += 1

    def record_db(self, ready: bool, latency_ms: float) -> None:
        with self._lock:
            self.db_ready = 1 if ready else 0
            self.db_latency_ms = max(0.0, float(latency_ms))

    def record_sessions(self, active: int) -> None:
        with self._lock:
            self.active_sessions = max(0, int(active))

    def record_ai_investigation(self, mode: str, status: str, duration_ms: float) -> None:
        with self._lock:
            self.ai_investigations[(mode[:32], status[:32])] += 1
            self.ai_duration_sum += max(0.0, duration_ms / 1000.0)
            self.ai_duration_count += 1

    def record_agent_tool(self, agent: str, authorized: bool, outcome: str) -> None:
        with self._lock:
            self.agent_tool_calls[(agent[:24], "true" if authorized else "false", outcome[:24])] += 1

    def record_provider_failure(self, provider: str, reason: str) -> None:
        with self._lock:
            self.provider_failures[(provider[:32], reason[:32])] += 1

    def summary(self) -> dict[str, Any]:
        with self._lock:
            total = sum(self.http_requests.values())
            err_5xx = sum(v for (_, _, s), v in self.http_requests.items() if s.startswith("5"))
            err_429 = sum(v for (_, _, s), v in self.http_requests.items() if s == "429")
            auth_4xx = sum(self.auth_denied.values())
            avg_ai_ms = (
                (self.ai_duration_sum / self.ai_duration_count) * 1000.0
                if self.ai_duration_count
                else 0.0
            )
            return {
                "http_total": total,
                "http_5xx": err_5xx,
                "http_5xx_rate": (err_5xx / total) if total else 0.0,
                "http_429": err_429,
                "auth_denied": auth_4xx,
                "db_ready": self.db_ready,
                "db_latency_ms": round(self.db_latency_ms, 3),
                "active_sessions": self.active_sessions,
                "provider_failures": sum(self.provider_failures.values()),
                "unauthorized_tool_calls": sum(
                    v for (_, auth, _), v in self.agent_tool_calls.items() if auth == "false"
                ),
                "ai_investigations": self.ai_duration_count,
                "ai_avg_ms": round(avg_ai_ms, 2),
            }

    def render_prometheus(self) -> str:
        lines: list[str] = [
            "# HELP nexus_http_requests_total Total HTTP requests by method, route template, and status.",
            "# TYPE nexus_http_requests_total counter",
        ]
        with self._lock:
            for (method, route, status), count in sorted(self.http_requests.items()):
                lines.append(
                    f'nexus_http_requests_total{{method="{_prom_escape(method)}",route="{_prom_escape(route)}",status="{status}"}} {count}'
                )
            lines.extend(
                [
                    "# HELP nexus_http_request_duration_seconds HTTP request duration histogram.",
                    "# TYPE nexus_http_request_duration_seconds histogram",
                ]
            )
            for (method, route), count in sorted(self.http_latency_count.items()):
                buckets = self.http_latency_buckets[(method, route)]
                labels = f'method="{_prom_escape(method)}",route="{_prom_escape(route)}"'
                for bound, bcount in zip(LATENCY_BUCKETS, buckets):
                    lines.append(
                        f'nexus_http_request_duration_seconds_bucket{{{labels},le="{bound}"}} {bcount}'
                    )
                lines.append(f'nexus_http_request_duration_seconds_bucket{{{labels},le="+Inf"}} {count}')
                lines.append(
                    f"nexus_http_request_duration_seconds_sum{{{labels}}} {self.http_latency_sum[(method, route)]:.6f}"
                )
                lines.append(f"nexus_http_request_duration_seconds_count{{{labels}}} {count}")
            lines.extend(
                [
                    "# HELP nexus_db_ready Database readiness gauge (1=ready, 0=unavailable).",
                    "# TYPE nexus_db_ready gauge",
                    f"nexus_db_ready {self.db_ready}",
                    "# HELP nexus_db_latency_ms Last database readiness probe latency in ms.",
                    "# TYPE nexus_db_latency_ms gauge",
                    f"nexus_db_latency_ms {self.db_latency_ms:.3f}",
                    "# HELP nexus_active_sessions Currently active sessions.",
                    "# TYPE nexus_active_sessions gauge",
                    f"nexus_active_sessions {self.active_sessions}",
                    "# HELP nexus_rate_limit_rejected_total Requests rejected by rate limiting.",
                    "# TYPE nexus_rate_limit_rejected_total counter",
                ]
            )
            for scope, count in sorted(self.rate_limit_rejected.items()):
                lines.append(f'nexus_rate_limit_rejected_total{{scope="{_prom_escape(scope)}"}} {count}')
            lines.extend(
                [
                    "# HELP nexus_ai_investigations_total AI investigations by mode and status.",
                    "# TYPE nexus_ai_investigations_total counter",
                ]
            )
            for (mode, status), count in sorted(self.ai_investigations.items()):
                lines.append(
                    f'nexus_ai_investigations_total{{mode="{_prom_escape(mode)}",status="{_prom_escape(status)}"}} {count}'
                )
            lines.extend(
                [
                    "# HELP nexus_ai_investigation_duration_seconds_sum Cumulative AI investigation duration.",
                    "# TYPE nexus_ai_investigation_duration_seconds_sum counter",
                    f"nexus_ai_investigation_duration_seconds_sum {self.ai_duration_sum:.6f}",
                    "# HELP nexus_ai_investigation_duration_seconds_count Total AI investigations timed.",
                    "# TYPE nexus_ai_investigation_duration_seconds_count counter",
                    f"nexus_ai_investigation_duration_seconds_count {self.ai_duration_count}",
                    "# HELP nexus_agent_tool_calls_total Agent tool invocations.",
                    "# TYPE nexus_agent_tool_calls_total counter",
                ]
            )
            for (agent, auth, outcome), count in sorted(self.agent_tool_calls.items()):
                lines.append(
                    f'nexus_agent_tool_calls_total{{agent="{_prom_escape(agent)}",authorized="{auth}",outcome="{_prom_escape(outcome)}"}} {count}'
                )
            lines.extend(
                [
                    "# HELP nexus_provider_failures_total External provider failure count.",
                    "# TYPE nexus_provider_failures_total counter",
                ]
            )
            for (provider, reason), count in sorted(self.provider_failures.items()):
                lines.append(
                    f'nexus_provider_failures_total{{provider="{_prom_escape(provider)}",reason="{_prom_escape(reason)}"}} {count}'
                )
        return "\n".join(lines) + "\n"


def _is_safe_endpoint(url: str, allow_external_https: bool) -> bool:
    parsed = urlparse(url)
    if parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}:
        return True
    if allow_external_https and parsed.scheme == "https" and bool(parsed.hostname):
        return True
    return False


def export_span_record(
    span: dict[str, Any],
    *,
    endpoint: str = "",
    allow_external_https: bool = False,
) -> bool:
    """Optional loopback-first OTel-compatible span export (no prompt or raw user data)."""
    target = endpoint or os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if not target:
        return False
    if not _is_safe_endpoint(target, allow_external_https):
        return False
    sanitized = {
        k: span.get(k)
        for k in (
            "trace_id",
            "span_id",
            "parent_span_id",
            "agent",
            "operation",
            "outcome",
            "latency_ms",
            "mode",
        )
        if k in span
    }
    try:
        with httpx.Client(timeout=1.0, follow_redirects=False) as client:
            resp = client.post(target, json={"resourceSpans": [sanitized]})
            return 200 <= resp.status_code < 300
    except Exception:
        return False


class AlertEvaluator:
    """Evaluates configured operational alert rules with cooldown deduplication."""

    def __init__(self, rules_path: str | Path | None = None) -> None:
        default_path = Path(__file__).resolve().parents[2] / "config" / "alerts.json"
        raw = json.loads(Path(rules_path or default_path).read_text(encoding="utf-8"))
        self.rules: list[dict[str, Any]] = raw.get("rules", [])
        self._last_fired: dict[str, float] = {}

    def evaluate(self, snapshot: dict[str, Any], *, now: float | None = None) -> list[dict[str, Any]]:
        ts = time.monotonic() if now is None else now
        fired: list[dict[str, Any]] = []
        for rule in self.rules:
            metric = rule["metric"]
            op = rule["op"]
            threshold = float(rule["threshold"])
            cooldown = float(rule.get("cooldown_seconds", 60))
            val = float(snapshot.get(metric, 0.0))
            triggered = (
                (op == ">" and val > threshold)
                or (op == ">=" and val >= threshold)
                or (op == "<" and val < threshold)
                or (op == "==" and val == threshold)
            )
            if not triggered:
                continue
            last = self._last_fired.get(rule["id"])
            if last is not None and ts - last < cooldown:
                continue
            self._last_fired[rule["id"]] = ts
            fired.append(
                {
                    "alert_id": rule["id"],
                    "severity": rule["severity"],
                    "metric": metric,
                    "observed": val,
                    "threshold": threshold,
                    "summary": rule["summary"],
                    "source": "nexus-observability",
                }
            )
        return fired


def dispatch_alert(
    alert: dict[str, Any],
    webhook_url: str,
    *,
    allow_external_https: bool = False,
) -> bool:
    """Deliver a sanitized alert JSON payload to a loopback receiver (or approved HTTPS sink)."""
    if not webhook_url or not _is_safe_endpoint(webhook_url, allow_external_https):
        raise ValueError("Alert webhook must use loopback HTTP or explicitly enabled HTTPS")
    with httpx.Client(timeout=2.0, follow_redirects=False) as client:
        response = client.post(webhook_url, json=alert)
        return 200 <= response.status_code < 300
