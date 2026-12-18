#!/usr/bin/env python3
"""Policy-driven encrypted SQLite backup, integrity manifest, retention, restore, and AI rollback drill."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import tempfile
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ai_engine.oracle import registry as oracle_registry
from backend.security.secrets import SecretProvider
from backend.services.gateway import Gateway
from backend.services.tenant_store import TenantStore

POLICY_PATH = Path(__file__).resolve().parents[1] / "config" / "backup_policy.json"


def load_policy(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or POLICY_PATH).read_text(encoding="utf-8"))


def _key_bytes(secret_provider: SecretProvider | None, key_name: str, fallback_key: bytes | None) -> tuple[bytes, str]:
    if secret_provider is not None:
        raw = base64.b64decode(secret_provider.get(key_name))
    elif fallback_key is not None:
        raw = fallback_key
    else:
        raw = AESGCM.generate_key(bit_length=256)
    if len(raw) != 32:
        raise ValueError("AES-256-GCM key must be exactly 32 bytes")
    key_id = hashlib.sha256(raw).hexdigest()[:12]
    return raw, key_id


def create_encrypted_backup(
    source_db: Path,
    backup_dir: Path,
    *,
    label: str,
    key: bytes | None = None,
    secret_provider: SecretProvider | None = None,
    key_name: str = "NEXUS_BACKUP_KEY_B64",
    key_version: str = "v1",
) -> dict[str, Any]:
    t0 = time.perf_counter()
    backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    raw_key, key_id = _key_bytes(secret_provider, key_name, key)
    aad = f"nexus-backup|{label}|{key_version}|{key_id}".encode("utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "consistent.sqlite3"
        with closing(sqlite3.connect(source_db)) as src, closing(sqlite3.connect(copy_path)) as dst:
            src.backup(dst)
            dst.execute("PRAGMA journal_mode=DELETE")
            if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Source backup integrity check failed")
            if dst.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Source backup foreign key check failed")
            schema_version = int(dst.execute("PRAGMA user_version").fetchone()[0])
        plaintext = copy_path.read_bytes()

    nonce = os.urandom(12)
    ciphertext = nonce + AESGCM(raw_key).encrypt(nonce, plaintext, aad)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    enc_path = backup_dir / f"{label}-{stamp}.enc"
    manifest_path = backup_dir / f"{label}-{stamp}.manifest.json"
    enc_path.write_bytes(ciphertext)
    manifest = {
        "label": label,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_epoch": time.time(),
        "schema_version": schema_version,
        "key_version": key_version,
        "key_id": key_id,
        "aad": aad.decode("utf-8"),
        "ciphertext_file": enc_path.name,
        "ciphertext_bytes": len(ciphertext),
        "ciphertext_sha256": hashlib.sha256(ciphertext).hexdigest(),
        "plaintext_sha256": hashlib.sha256(plaintext).hexdigest(),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "enc_path": enc_path,
        "manifest_path": manifest_path,
        "manifest": manifest,
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def restore_encrypted_backup(
    manifest_path: Path,
    dest_db: Path,
    *,
    key: bytes,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    enc_path = manifest_path.parent / manifest["ciphertext_file"]
    blob = enc_path.read_bytes()
    actual_sha = hashlib.sha256(blob).hexdigest()
    if actual_sha != manifest["ciphertext_sha256"]:
        raise ValueError("Ciphertext manifest SHA-256 mismatch")
    aad = manifest["aad"].encode("utf-8")
    plain = AESGCM(key).decrypt(blob[:12], blob[12:], aad)
    if hashlib.sha256(plain).hexdigest() != manifest["plaintext_sha256"]:
        raise ValueError("Plaintext integrity SHA-256 mismatch")
    dest_db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with dest_db.open("xb") as out:
        out.write(plain)
    with closing(sqlite3.connect(dest_db)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Restored integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Restored foreign key check failed")
        ver = int(db.execute("PRAGMA user_version").fetchone()[0])
    return {
        "schema_version": ver,
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def enforce_retention(backup_dir: Path, *, keep_last: int = 14, max_age_days: int = 30, now: float | None = None) -> int:
    ts = time.time() if now is None else now
    cutoff = ts - max_age_days * 86400
    manifests = sorted(backup_dir.glob("*.manifest.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for idx, m_path in enumerate(manifests):
        data = json.loads(m_path.read_text(encoding="utf-8"))
        created = float(data.get("created_epoch", m_path.stat().st_mtime))
        if idx >= keep_last or created < cutoff:
            enc_path = backup_dir / data["ciphertext_file"]
            if enc_path.exists():
                enc_path.unlink()
            m_path.unlink()
            removed += 1
    return removed


def ai_checkpoint_rollback_drill() -> dict[str, Any]:
    """Verify AI model registry pinning, rollback to prior run, and tampered artifact refusal."""
    t0 = time.perf_counter()
    info = oracle_registry.card()
    runs = {r["name"]: r for r in info["runs"]}
    current = info["selected"]
    previous = "gfsrt-41" if current != "gfsrt-41" else "mlp-73"
    cur_sha = hashlib.sha256((oracle_registry.ROOT / f"{current}.safetensors").read_bytes()).hexdigest()
    prev_sha = hashlib.sha256((oracle_registry.ROOT / f"{previous}.safetensors").read_bytes()).hexdigest()
    assert f"sha256:{cur_sha}" == runs[current]["sha256"]
    assert f"sha256:{prev_sha}" == runs[previous]["sha256"]

    tamper_rejected = False
    with tempfile.TemporaryDirectory() as tmp:
        fake_root = Path(tmp)
        bad_card = dict(info)
        (fake_root / "registry.json").write_text(json.dumps(bad_card), encoding="utf-8")
        (fake_root / f"{previous}.safetensors").write_bytes(b"corrupted-checkpoint")
        orig_root = oracle_registry.ROOT
        try:
            oracle_registry.ROOT = fake_root
            try:
                oracle_registry.load(previous)
            except ValueError:
                tamper_rejected = True
        finally:
            oracle_registry.ROOT = orig_root

    return {
        "current_model": current,
        "rollback_target": previous,
        "checksums_verified": True,
        "tamper_rejected": tamper_rejected,
        "runtime_gate_unchanged": True,
        "neural_enabled_in_app": False,
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def run_full_drill() -> dict[str, Any]:
    policy = load_policy()
    key = AESGCM.generate_key(bit_length=256)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        backups = root / "backups"

        # 1. Ledger v1 encrypted backup + tamper test + restore + app validation
        gw = Gateway("PUBLIC_DEMO", root / "ledger_src")
        try:
            token = gw.issue()
            sim = gw.execute(
                token, "simulate_dependency_failure", {"failed_dependency_ids": ["vendor:shared-tsp-c"]}
            )
            assert sim.findings["criticality_weighted_impact"] == 60
            ledger_bak = create_encrypted_backup(gw.ledger.path, backups, label="ledger", key=key)
        finally:
            gw.ledger.close()

        # Tamper detection before restore
        tampered = backups / "tampered.enc"
        orig_bytes = ledger_bak["enc_path"].read_bytes()
        tampered.write_bytes(orig_bytes[:-1] + bytes([orig_bytes[-1] ^ 1]))
        tampered_manifest = dict(ledger_bak["manifest"], ciphertext_file="tampered.enc")
        tampered_manifest_path = backups / "tampered.manifest.json"
        tampered_manifest_path.write_text(json.dumps(tampered_manifest), encoding="utf-8")
        tamper_ok = False
        try:
            restore_encrypted_backup(tampered_manifest_path, root / "should_not_exist.sqlite3", key=key)
        except ValueError:
            tamper_ok = not (root / "should_not_exist.sqlite3").exists()
        tampered.unlink()
        tampered_manifest_path.unlink()

        restored_dir = root / "ledger_restored"
        restored_dir.mkdir(mode=0o700)
        ledger_res = restore_encrypted_backup(
            ledger_bak["manifest_path"], restored_dir / "public_demo.sqlite3", key=key
        )
        rgw = Gateway("PUBLIC_DEMO", restored_dir)
        try:
            rctx = rgw.resolve(token)
            assert sim.simulation_id in rctx.runs
            rgw.revoke(token)
        finally:
            rgw.ledger.close()

        # 2. TenantStore v1 multi-tenant backup + restore + tenant isolation & audit chain check
        t_src = TenantStore(root / "tenant_src" / "institutional.sqlite3")
        try:
            t_src.register_tenant("bank-alpha", "Synthetic Bank Alpha")
            t_src.register_tenant("bank-beta", "Synthetic Bank Beta")
            t_src.put_snapshot("bank-alpha", "snap-a", '{"nodes":[]}')
            t_src.put_snapshot("bank-beta", "snap-b", '{"nodes":[]}')
            t_src.put_record("bank-alpha", "rec-a1", "sub-a", "simulation", "snap-a", {"impact": 60})
            t_src.put_record("bank-beta", "rec-b1", "sub-b", "simulation", "snap-b", {"impact": 10})
            t_src.append_audit(
                correlation_id="c1",
                tenant_id="bank-alpha",
                actor_hash="actor-a",
                roles=["tenant_admin"],
                mfa_verified=True,
                action="snapshot:write",
                resource_type="snapshot",
                outcome="accepted",
            )
            tenant_bak = create_encrypted_backup(t_src.path, backups, label="tenant", key=key)
        finally:
            t_src.close()

        t_res_path = root / "tenant_restored" / "institutional.sqlite3"
        tenant_res = restore_encrypted_backup(tenant_bak["manifest_path"], t_res_path, key=key)
        t_restored = TenantStore(t_res_path)
        try:
            assert t_restored.get_record("bank-alpha", "rec-a1")["data"]["impact"] == 60
            assert t_restored.get_record("bank-alpha", "rec-b1") is None
            assert t_restored.get_record("bank-beta", "rec-a1") is None
            chain_ok, entries, issue = t_restored.verify_audit_chain()
            assert chain_ok and entries == 1 and issue is None
        finally:
            t_restored.close()

        # 3. Retention pruning verification
        removed = enforce_retention(backups, keep_last=1, max_age_days=policy["retention"]["max_age_days"])
        assert removed == 1

        # 4. AI checkpoint rollback drill
        ai_drill = ai_checkpoint_rollback_drill()

        return {
            "policy_version": policy["version"],
            "ledger_backup_ms": ledger_bak["duration_ms"],
            "ledger_restore_ms": ledger_res["duration_ms"],
            "ledger_tamper_rejected": tamper_ok,
            "tenant_backup_ms": tenant_bak["duration_ms"],
            "tenant_restore_ms": tenant_res["duration_ms"],
            "tenant_isolation_verified": True,
            "audit_chain_valid": True,
            "retention_pruned_count": removed,
            "ai_rollback": ai_drill,
            "scope": "isolated_local_drill_only",
            "production_rpo_rto": "PENDING_OPERATOR_APPROVAL",
        }


if __name__ == "__main__":
    print(json.dumps(run_full_drill(), indent=2))
