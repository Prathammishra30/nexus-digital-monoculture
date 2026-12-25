"""NEXUS Structured Logging Configuration.

Configures structured application logging with timestamp formatting,
optional size-based file rotation with restrictive permissions and retention cleanup,
and sensitive token / credential / PII redaction filters.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Redaction patterns for sensitive authorization tokens, keys, and PII-like fields
SENSITIVE_PATTERNS = [
    re.compile(r"Bearer\s+[^\s,\"]+", re.IGNORECASE),
    re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    re.compile(r"(?:github_pat_|AIza)[A-Za-z0-9_\-]{20,}"),
    re.compile(r"(ghp_[A-Za-z0-9_]{36})"),
    re.compile(r"(sk-[A-Za-z0-9_-]{20,})"),
    re.compile(r"(?:x-api-key|x-goog-api-key|x-nexus-identity|client_secret|password|secret|token)\s*[:=]\s*[^\s,&\"']+", re.IGNORECASE),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b"),
]


class SensitiveDataFilter(logging.Filter):
    """Filter that masks API keys, JWTs, passwords, tokens, and PII-like strings in logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        rendered = record.getMessage()
        for variable in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
            value = os.getenv(variable)
            if value:
                rendered = rendered.replace(value, "[REDACTED]")
        for pattern in SENSITIVE_PATTERNS:
            rendered = pattern.sub("[REDACTED]", rendered)
        record.msg, record.args = rendered, ()
        return True


class StructuredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "time": self.formatTime(record),
                "level": record.levelname,
                "name": record.name,
                "message": record.getMessage(),
            }
        )


def prune_rotated_logs(log_dir: Path, retention_days: int) -> int:
    """Remove rotated log files older than ``retention_days``."""
    if not log_dir.exists() or retention_days <= 0:
        return 0
    cutoff = time.time() - retention_days * 86400
    removed = 0
    for path in log_dir.glob("nexus.log*"):
        try:
            if path.is_file() and not path.is_symlink() and path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed


def create_rotating_handler(
    log_dir: str | Path,
    *,
    max_bytes: int = 10_485_760,
    backup_count: int = 10,
    retention_days: int = 180,
    formatter: logging.Formatter | None = None,
) -> RotatingFileHandler:
    """Create a permission-restricted rotating log file handler."""
    directory = Path(log_dir)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    prune_rotated_logs(directory, retention_days)
    log_file = directory / "nexus.log"
    handler = RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    try:
        os.chmod(log_file, 0o600)
    except OSError:
        pass
    handler.setFormatter(formatter or StructuredFormatter())
    handler.addFilter(SensitiveDataFilter())
    return handler


def setup_logging(log_level: str = "INFO", app_env: str = "development", log_dir: str = "") -> None:
    """Initialize system-wide logging configuration."""
    level = getattr(logging, log_level.upper(), logging.INFO)

    formatter = (
        logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s:%(lineno)d] - %(message)s")
        if app_env == "development"
        else StructuredFormatter()
    )
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    handler.addFilter(SensitiveDataFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    if not root_logger.handlers:
        root_logger.addHandler(handler)

    for existing in root_logger.handlers:
        if not any(isinstance(item, SensitiveDataFilter) for item in existing.filters):
            existing.addFilter(SensitiveDataFilter())

    target_dir = log_dir or os.getenv("NEXUS_LOG_DIR", "")
    if target_dir:
        has_file = any(isinstance(h, RotatingFileHandler) for h in root_logger.handlers)
        if not has_file:
            max_bytes = int(os.getenv("NEXUS_LOG_MAX_BYTES", "10485760"))
            backups = int(os.getenv("NEXUS_LOG_BACKUP_COUNT", "10"))
            retention = int(os.getenv("NEXUS_LOG_RETENTION_DAYS", "180"))
            root_logger.addHandler(
                create_rotating_handler(
                    target_dir,
                    max_bytes=max_bytes,
                    backup_count=backups,
                    retention_days=retention,
                    formatter=StructuredFormatter(),
                )
            )


def get_logger(name: str) -> logging.Logger:
    """Return a named logger with sensitive data filtering enabled."""
    logger = logging.getLogger(name)
    logger.addFilter(SensitiveDataFilter())
    return logger
