"""Phase 5D hardening tests: secrets, Redis RESP2 limiter, metrics, alerts, logging, backup/DR."""

from __future__ import annotations

import json
import logging
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient

from backend.app.config import Settings, validate_production
from backend.app.logging import SensitiveDataFilter, create_rotating_handler, prune_rotated_logs
from backend.app.main import app
from backend.observability import AlertEvaluator, TelemetryRegistry, dispatch_alert, export_span_record
from backend.security.ratelimit import LocalSlidingWindowLimiter, RedisRateLimiter
from backend.security.secrets import (
    EnvSecretProvider,
    FileMountSecretProvider,
    HttpVaultSecretProvider,
    SecretError,
)
from scripts.backup_manager import (
    ai_checkpoint_rollback_drill,
    restore_encrypted_backup,
    run_full_drill,
)


def _valid_prod_overrides():
    return dict(
        app_env="production",
        execution_mode="PUBLIC_DEMO",
        tls_enabled=True,
        auth_mode="oidc",
        debug=False,
        oidc_issuer="https://idp.example.org",
        oidc_audience="nexus-api",
        oidc_jwks_uri="https://idp.example.org/.well-known/jwks.json",
        secret_provider="vault",  # pragma: allowlist secret
        vault_addr="https://vault.example.org",
        rate_limit_backend="redis",
        redis_url="rediss://redis.example.org:6380",
        log_retention_days=180,
        metrics_token="x" * 32,
        cors_origins=["https://nexus.example.org"],
    )


def test_validate_production_accepts_hardened_and_rejects_unsafe():
    base = Settings().model_copy(update=_valid_prod_overrides())
    assert validate_production(base).auth_mode == "oidc"
    for bad in [
        {"auth_mode": "demo"},
        {"tls_enabled": False},
        {"execution_mode": "LOCAL_DEMO"},
        {"redis_url": "redis://cache.example.org"},
        {"debug": True},
        {"oidc_issuer": "http://idp.example.org"},
        {"secret_provider": "env"},  # pragma: allowlist secret
        {"rate_limit_backend": "memory"},
        {"log_retention_days": 30},
        {"metrics_token": "short"},
        {"cors_origins": ["http://insecure.example.org"]},
        {"cors_origins": ["*"]},
    ]:
        with pytest.raises(ValueError):
            validate_production(base.model_copy(update=bad))


def test_secret_providers_env_file_and_vault(tmp_path, monkeypatch):
    monkeypatch.setenv("MY_TEST_KEY", "changeme_placeholder")
    with pytest.raises(SecretError):
        EnvSecretProvider(strict=True).get("MY_TEST_KEY")

    sec_dir = tmp_path / "secrets"
    sec_dir.mkdir()
    (sec_dir / "db_pass").write_text("s3cr3t-value\n", encoding="utf-8")
    fp = FileMountSecretProvider(sec_dir)
    assert fp.get("db_pass") == "s3cr3t-value"
    with pytest.raises(SecretError):
        fp.get("../escape")

    hits = []

    class VaultHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_GET(self):
            hits.append((self.path, self.headers.get("X-Vault-Token")))
            if self.headers.get("X-Vault-Token") != "vt-good":
                self.send_response(403)
                self.end_headers()
                return
            body = json.dumps({"data": {"data": {"value": f"rotated-{len(hits)}"}}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = HTTPServer(("127.0.0.1", 0), VaultHandler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        with pytest.raises(ValueError):
            HttpVaultSecretProvider(url, "vt-good", allow_loopback_http=False)
        vp = HttpVaultSecretProvider(url, "vt-good", allow_loopback_http=True, ttl_seconds=60)
        assert vp.get("nexus_key") == "rotated-1"
        assert vp.get("nexus_key") == "rotated-1"  # served from cache
        vp.invalidate("nexus_key")
        assert vp.get("nexus_key") == "rotated-2"
    finally:
        srv.shutdown()
        srv.server_close()


def test_local_and_redis_rate_limiters():
    local = LocalSlidingWindowLimiter(global_rpm=10, max_active=4, per_tenant_rpm=2, per_principal_rpm=1)
    assert local.enter(tenant_id="t1", principal_id="u1").allowed is True
    local.leave()
    assert local.enter(tenant_id="t1", principal_id="u1").scope == "principal"
    assert local.enter(tenant_id="t1", principal_id="u2").allowed is True
    local.leave()
    assert local.enter(tenant_id="t1", principal_id="u3").scope == "tenant"
    assert local.enter(tenant_id="t2", principal_id="u4").allowed is True

    # Loopback minimal RESP2 server
    counts: dict[str, int] = {}
    sock_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock_srv.bind(("127.0.0.1", 0))
    sock_srv.listen(5)
    port = sock_srv.getsockname()[1]
    stop = threading.Event()

    def serve():
        sock_srv.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = sock_srv.accept()
            except TimeoutError:
                continue
            with conn:
                data = conn.recv(4096).decode("utf-8", errors="ignore")
                if "EVAL" in data:
                    key = next((line for line in data.splitlines() if line.startswith("nexus:rl:")), "default")
                    counts[key] = counts.get(key, 0) + 1
                    conn.sendall(f":{counts[key]}\r\n".encode("ascii"))
                else:
                    conn.sendall(b"+OK\r\n")

    th = threading.Thread(target=serve, daemon=True)
    th.start()
    try:
        rl = RedisRateLimiter(f"redis://127.0.0.1:{port}", per_tenant_rpm=2, per_principal_rpm=2, per_peer_rpm=5)
        assert rl.enter(tenant_id="bank-a").allowed is True
        assert rl.enter(tenant_id="bank-a").allowed is True
        dec = rl.enter(tenant_id="bank-a")
        assert dec.allowed is False and dec.scope == "tenant"
        assert rl.enter(tenant_id="bank-b").allowed is True
    finally:
        stop.set()
        th.join(timeout=2.0)
        sock_srv.close()

    # Fail-closed when Redis unreachable
    dead = RedisRateLimiter("redis://127.0.0.1:1", timeout_seconds=0.2, fail_closed=True)
    dec_dead = dead.enter(tenant_id="bank-a")
    assert dec_dead.allowed is False and dec_dead.scope == "redis_unavailable"


def test_metrics_alerts_otel_and_log_redaction(tmp_path, monkeypatch):
    reg = TelemetryRegistry()
    reg.record_http("GET", "/health", 200, 0.015)
    reg.record_http("POST", "/api/v1/simulate/kill", 500, 0.12)
    reg.record_ai_investigation("OFFLINE_DETERMINISTIC", "COMPLETED", 42.0)
    reg.record_agent_tool("risk", False, "failed")
    reg.record_provider_failure("Gemini", "TimeoutError")
    reg.record_db(False, 5.2)

    prom = reg.render_prometheus()
    assert 'nexus_http_requests_total{method="GET",route="/health",status="200"} 1' in prom
    assert "nexus_http_request_duration_seconds_bucket" in prom
    assert "nexus_db_ready 0" in prom
    assert "nexus_provider_failures_total" in prom

    # Evaluate and deliver alerts to loopback receiver
    received = []

    class Sink(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            received.append(json.loads(self.rfile.read(length)))
            self.send_response(202)
            self.end_headers()

    srv = HTTPServer(("127.0.0.1", 0), Sink)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/hook"
        evaluator = AlertEvaluator()
        fired = evaluator.evaluate(reg.summary(), now=100.0)
        assert any(a["alert_id"] == "db_unavailable" for a in fired)
        assert any(a["alert_id"] == "unauthorized_tool_attempt" for a in fired)
        for alert in fired:
            assert dispatch_alert(alert, url) is True
        # Cooldown suppresses immediate duplicate
        assert evaluator.evaluate(reg.summary(), now=110.0) == []
        assert len(received) == len(fired)
        assert export_span_record({"trace_id": "t1", "agent": "risk", "latency_ms": 1.2}, endpoint=url) is True
    finally:
        srv.shutdown()
        srv.server_close()

    # /metrics token enforcement
    monkeypatch.setattr(app.state, "metrics_token", "m" * 32)
    client = TestClient(app)
    assert client.get("/metrics").status_code == 403
    ok_resp = client.get("/metrics", headers={"Authorization": "Bearer " + "m" * 32})
    assert ok_resp.status_code == 200 and "nexus_http_requests_total" in ok_resp.text

    # Redaction covers JWT, email, PAN, Aadhaar, x-api-key, secret=
    filt = SensitiveDataFilter()
    rec = logging.LogRecord(
        "test", logging.INFO, "", 1,
        "jwt=eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJhIn0.sig1234567890 mail=alice@bank.example "  # pragma: allowlist secret
        "pan=ABCDE1234F uid=1234 5678 9012 x-api-key: supersecretvalue",
        (), None,
    )
    filt.filter(rec)
    msg = rec.getMessage()
    for secret in ("eyJhbGci", "alice@bank.example", "ABCDE1234F", "1234 5678 9012", "supersecretvalue"):  # pragma: allowlist secret
        assert secret not in msg

    # Log rotation and retention pruning
    handler = create_rotating_handler(tmp_path / "logs", max_bytes=200, backup_count=2, retention_days=1)
    test_log = logging.getLogger("nexus.rotation.test")
    test_log.addHandler(handler)
    test_log.setLevel(logging.INFO)
    for i in range(15):
        test_log.info("event-%d %s", i, "x" * 60)
    handler.close()
    test_log.removeHandler(handler)
    assert len(list((tmp_path / "logs").glob("nexus.log*"))) >= 2
    old = tmp_path / "logs" / "nexus.log.old"
    old.write_text("old", encoding="utf-8")
    os.utime(old, (time.time() - 10 * 86400, time.time() - 10 * 86400))
    assert prune_rotated_logs(tmp_path / "logs", 1) == 1


def test_backup_dr_and_ai_rollback_drill(tmp_path):
    report = run_full_drill()
    assert report["ledger_tamper_rejected"] is True
    assert report["tenant_isolation_verified"] is True
    assert report["audit_chain_valid"] is True
    assert report["retention_pruned_count"] == 1
    assert report["ai_rollback"]["tamper_rejected"] is True
    assert report["ai_rollback"]["neural_enabled_in_app"] is False

    # Verify GCM InvalidTag even if attacker updates manifest SHA-256
    import hashlib
    key = AESGCM.generate_key(bit_length=256)
    bad_blob = os.urandom(12) + b"corrupted-ciphertext-body-bytes-here"
    enc = tmp_path / "bad.enc"
    enc.write_bytes(bad_blob)
    manifest = tmp_path / "bad.manifest.json"
    manifest.write_text(json.dumps({
        "ciphertext_file": "bad.enc",
        "ciphertext_sha256": hashlib.sha256(bad_blob).hexdigest(),
        "plaintext_sha256": "0" * 64,
        "aad": "nexus-backup|x|v1|id",
    }))
    with pytest.raises(InvalidTag):
        restore_encrypted_backup(manifest, tmp_path / "out.sqlite3", key=key)
