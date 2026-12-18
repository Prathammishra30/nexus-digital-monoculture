"""Observability, Prometheus metrics, OTel hook, and local alerting."""

from .telemetry import (
    AlertEvaluator,
    TelemetryRegistry,
    dispatch_alert,
    export_span_record,
)

__all__ = [
    "AlertEvaluator",
    "TelemetryRegistry",
    "dispatch_alert",
    "export_span_record",
]
