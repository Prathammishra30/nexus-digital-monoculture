"""Tenant-scoped SQLite store for institutional auth, revocation, data export/deletion, and audit.

Kept deliberately separate from ``backend/services/ledger.py`` (Ledger v1) so existing
synthetic demo recovery and rollback against release ``1c51b11`` remain 100% compatible.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from backend.security.payloads import Payloads

VERSION = 1
DEFAULT_RETENTION_DAYS = 180
GENESIS_HASH = "0" * 64

SCHEMA_V1 = (
    """CREATE TABLE tenants (
        tenant_id TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        created_at REAL NOT NULL,
        retention_days INTEGER NOT NULL CHECK(retention_days >= 1 AND retention_days <= 3650),
        status TEXT NOT NULL CHECK(status IN ('active','suspended','deleted'))
    )""",
    """CREATE TABLE revoked_tokens (
        jti TEXT PRIMARY KEY,
        tenant_id TEXT NOT NULL,
        expires_at REAL NOT NULL,
        revoked_at REAL NOT NULL,
        reason TEXT NOT NULL
    )""",
    """CREATE TABLE tenant_snapshots (
        tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
        snapshot_hash TEXT NOT NULL,
        graph_json TEXT NOT NULL,
        created_at REAL NOT NULL,
        PRIMARY KEY(tenant_id, snapshot_hash)
    )""",
    """CREATE TABLE tenant_records (
        tenant_id TEXT NOT NULL,
        record_id TEXT NOT NULL,
        owner_sub TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('simulation','investigation','report','export_log')),
        snapshot_hash TEXT NOT NULL,
        data_json TEXT NOT NULL,
        created_at REAL NOT NULL,
        expires_at REAL NOT NULL,
        PRIMARY KEY(tenant_id, record_id),
        FOREIGN KEY(tenant_id, snapshot_hash)
            REFERENCES tenant_snapshots(tenant_id, snapshot_hash) ON DELETE CASCADE
    )""",
    """CREATE TABLE privileged_audit (
        seq INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        correlation_id TEXT NOT NULL,
        tenant_id TEXT NOT NULL,
        actor_hash TEXT NOT NULL,
        roles_json TEXT NOT NULL,
        mfa_verified INTEGER NOT NULL CHECK(mfa_verified IN (0,1)),
        action TEXT NOT NULL,
        resource_type TEXT NOT NULL,
        outcome TEXT NOT NULL,
        prev_hash TEXT NOT NULL,
        entry_hash TEXT NOT NULL
    )""",
)


def _audit_digest(prev_hash: str, row: dict[str, Any]) -> str:
    canonical = json.dumps(
        {
            "timestamp": row["timestamp"],
            "correlation_id": row["correlation_id"],
            "tenant_id": row["tenant_id"],
            "actor_hash": row["actor_hash"],
            "roles_json": row["roles_json"],
            "mfa_verified": row["mfa_verified"],
            "action": row["action"],
            "resource_type": row["resource_type"],
            "outcome": row["outcome"],
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class TenantStore:
    """Multi-tenant persistence with mandatory tenant scoping and tamper-evident audit chain."""

    def __init__(self, path: str | Path, *, key: bytes | None = None) -> None:
        self.payloads = Payloads(key)
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._lock = Lock()
        self._db: sqlite3.Connection | None = None
        try:
            self.migrate()
            # Detect wrong keys or storage mode before accepting any new writes.
            with self.transaction() as db:
                for query in (
                    "SELECT graph_json, tenant_id, snapshot_hash FROM tenant_snapshots LIMIT 1",
                    "SELECT data_json, tenant_id, snapshot_hash, record_id, kind FROM tenant_records LIMIT 1",
                ):
                    row = db.execute(query).fetchone()
                    if row:
                        self.payloads.open(*row)
        except Exception:
            self.close()
            raise

    @contextmanager
    def transaction(self):
        if not self._lock.acquire(timeout=2):
            raise sqlite3.OperationalError("Tenant store busy")
        try:
            if self._db is None:
                db = sqlite3.connect(self.path, timeout=2, check_same_thread=False)
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA secure_delete=ON")
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("PRAGMA synchronous=FULL")
                self._db = db
            with self._db as db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            self._lock.release()

    def migrate(self) -> None:
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for ddl in SCHEMA_V1:
                    db.execute(ddl)
                db.execute("PRAGMA user_version=1")
            elif version != VERSION:
                raise RuntimeError(f"Unsupported TenantStore schema version: {version}")
            schema = {
                row["name"]: row["sql"]
                for row in db.execute(
                    "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
            for ddl in SCHEMA_V1:
                table = ddl.split()[2]
                if schema.get(table) != ddl:
                    raise RuntimeError(f"Unexpected TenantStore schema for {table}")
            if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise RuntimeError("TenantStore foreign key integrity failure")

    def close(self) -> None:
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    def ready(self) -> bool:
        try:
            with self.transaction() as db:
                return db.execute("PRAGMA user_version").fetchone()[0] == VERSION
        except sqlite3.Error:
            return False

    def tenant_disabled(self, tenant_id: str) -> bool:
        """Unknown tenants have no rows yet and can be provisioned by an authorized admin."""
        with self.transaction() as db:
            row = db.execute("SELECT status FROM tenants WHERE tenant_id=?", (tenant_id,)).fetchone()
            return row is not None and row["status"] != "active"

    def register_tenant(
        self,
        tenant_id: str,
        display_name: str,
        *,
        retention_days: int = DEFAULT_RETENTION_DAYS,
    ) -> None:
        with self.transaction() as db:
            existing = db.execute(
                "SELECT status FROM tenants WHERE tenant_id=?", (tenant_id,)
            ).fetchone()
            if existing is not None and existing["status"] != "active":
                raise PermissionError(f"Tenant '{tenant_id}' is {existing['status']}")
            db.execute(
                """INSERT INTO tenants(tenant_id, display_name, created_at, retention_days, status)
                   VALUES (?, ?, ?, ?, 'active')
                   ON CONFLICT(tenant_id) DO UPDATE SET display_name=excluded.display_name,
                   retention_days=excluded.retention_days""",
                (tenant_id, display_name[:120], time.time(), retention_days),
            )

    def revoke_jti(self, jti: str, tenant_id: str, expires_at: float, reason: str = "logout") -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT OR REPLACE INTO revoked_tokens(jti, tenant_id, expires_at, revoked_at, reason)
                   VALUES (?, ?, ?, ?, ?)""",
                (jti, tenant_id, expires_at, time.time(), reason[:64]),
            )

    def is_jti_revoked(self, jti: str) -> bool:
        with self.transaction() as db:
            row = db.execute("SELECT 1 FROM revoked_tokens WHERE jti=?", (jti,)).fetchone()
            return row is not None

    def put_snapshot(self, tenant_id: str, snapshot_hash: str, graph_json: str) -> bool:
        with self.transaction() as db:
            inserted = db.execute(
                """INSERT INTO tenant_snapshots(tenant_id, snapshot_hash, graph_json, created_at)
                   VALUES (?, ?, ?, ?) ON CONFLICT(tenant_id, snapshot_hash) DO NOTHING""",
                (tenant_id, snapshot_hash, self.payloads.seal(graph_json, tenant_id, snapshot_hash), time.time()),
            )
            return inserted.rowcount == 1

    def get_snapshot(self, tenant_id: str, snapshot_hash: str) -> str | None:
        with self.transaction() as db:
            row = db.execute(
                "SELECT graph_json FROM tenant_snapshots WHERE tenant_id=? AND snapshot_hash=?",
                (tenant_id, snapshot_hash),
            ).fetchone()
            return self.payloads.open(row["graph_json"], tenant_id, snapshot_hash) if row else None

    def put_record(
        self,
        tenant_id: str,
        record_id: str,
        owner_sub: str,
        kind: str,
        snapshot_hash: str,
        data: dict[str, Any],
        *,
        ttl_days: int | None = None,
    ) -> bool:
        now = time.time()
        with self.transaction() as db:
            t_row = db.execute(
                "SELECT retention_days FROM tenants WHERE tenant_id=? AND status='active'",
                (tenant_id,),
            ).fetchone()
            if t_row is None:
                raise KeyError("Tenant not active")
            days = ttl_days if ttl_days is not None else int(t_row["retention_days"])
            expires_at = now + max(1, days) * 86400
            inserted = db.execute(
                """INSERT INTO tenant_records(
                       tenant_id, record_id, owner_sub, kind, snapshot_hash, data_json, created_at, expires_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(tenant_id, record_id) DO NOTHING""",
                (
                    tenant_id,
                    record_id,
                    owner_sub,
                    kind,
                    snapshot_hash,
                    self.payloads.seal(
                        json.dumps(data, separators=(",", ":"), allow_nan=False),
                        tenant_id, snapshot_hash, record_id, kind,
                    ),
                    now,
                    expires_at,
                ),
            )
            return inserted.rowcount == 1

    def _data(self, tenant_id, row):
        return json.loads(self.payloads.open(
            row["data_json"], tenant_id, row["snapshot_hash"], row["record_id"], row["kind"]
        ))

    def get_record(self, tenant_id: str, record_id: str) -> dict[str, Any] | None:
        with self.transaction() as db:
            row = db.execute(
                """SELECT record_id, owner_sub, kind, snapshot_hash, data_json, created_at, expires_at
                   FROM tenant_records
                   WHERE tenant_id=? AND record_id=? AND expires_at>?""",
                (tenant_id, record_id, time.time()),
            ).fetchone()
            if row is None:
                return None
            return {
                "tenant_id": tenant_id,
                "record_id": row["record_id"],
                "owner_sub": row["owner_sub"],
                "kind": row["kind"],
                "snapshot_hash": row["snapshot_hash"],
                "data": self._data(tenant_id, row),
                "created_at": row["created_at"],
                "expires_at": row["expires_at"],
            }

    def list_records(self, tenant_id: str, *, kind: str | None = None, metadata_only: bool = False,
                     limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        now = time.time()
        with self.transaction() as db:
            if not 1 <= limit <= 100 or offset < 0:
                raise ValueError("Invalid record page")
            if kind is None:
                rows = db.execute(
                    """SELECT record_id, kind, snapshot_hash, data_json, created_at, expires_at
                       FROM tenant_records WHERE tenant_id=? AND expires_at>? ORDER BY created_at DESC, record_id LIMIT ? OFFSET ?""",
                    (tenant_id, now, limit, offset),
                ).fetchall()
            else:
                rows = db.execute(
                    """SELECT record_id, kind, snapshot_hash, data_json, created_at, expires_at
                       FROM tenant_records WHERE tenant_id=? AND kind=? AND expires_at>? ORDER BY created_at DESC, record_id LIMIT ? OFFSET ?""",
                    (tenant_id, kind, now, limit, offset),
                ).fetchall()
            return [
                {
                    "record_id": r["record_id"],
                    "kind": r["kind"],
                    "snapshot_hash": r["snapshot_hash"],
                    **({} if metadata_only else {"data": self._data(tenant_id, r)}),
                    "created_at": r["created_at"],
                    "expires_at": r["expires_at"],
                }
                for r in rows
            ]

    def export_tenant_data(self, tenant_id: str) -> dict[str, Any]:
        """Tenant-scoped portability export (DPDP/GDPR data-export readiness)."""
        with self.transaction() as db:
            tenant = db.execute(
                "SELECT tenant_id, display_name, created_at, retention_days, status FROM tenants WHERE tenant_id=?",
                (tenant_id,),
            ).fetchone()
            if tenant is None:
                return {"tenant": None, "snapshots": [], "records": [], "audit_events": []}
            snaps = db.execute(
                "SELECT snapshot_hash, graph_json, created_at FROM tenant_snapshots WHERE tenant_id=?",
                (tenant_id,),
            ).fetchall()
            recs = db.execute(
                "SELECT record_id, kind, snapshot_hash, data_json, created_at, expires_at FROM tenant_records WHERE tenant_id=? AND expires_at>?",
                (tenant_id, time.time()),
            ).fetchall()
            audits = db.execute(
                """SELECT seq, timestamp, correlation_id, actor_hash, roles_json, mfa_verified,
                          action, resource_type, outcome, entry_hash
                   FROM privileged_audit WHERE tenant_id=? ORDER BY seq""",
                (tenant_id,),
            ).fetchall()
            return {
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "tenant": dict(tenant),
                "snapshots": [
                    {
                        "snapshot_hash": s["snapshot_hash"],
                        "graph": json.loads(self.payloads.open(s["graph_json"], tenant_id, s["snapshot_hash"])),
                        "created_at": s["created_at"],
                    }
                    for s in snaps
                ],
                "records": [
                    {
                        "record_id": r["record_id"],
                        "kind": r["kind"],
                        "snapshot_hash": r["snapshot_hash"],
                        "data": self._data(tenant_id, r),
                        "created_at": r["created_at"],
                        "expires_at": r["expires_at"],
                    }
                    for r in recs
                ],
                "audit_events": [dict(a) for a in audits],
            }

    def delete_tenant_data(self, tenant_id: str) -> dict[str, int]:
        """Secure cascading deletion for a single tenant (does not affect other tenants)."""
        with self.transaction() as db:
            rec_count = db.execute(
                "SELECT count(*) FROM tenant_records WHERE tenant_id=?", (tenant_id,)
            ).fetchone()[0]
            snap_count = db.execute(
                "SELECT count(*) FROM tenant_snapshots WHERE tenant_id=?", (tenant_id,)
            ).fetchone()[0]
            db.execute("DELETE FROM tenant_records WHERE tenant_id=?", (tenant_id,))
            db.execute("DELETE FROM tenant_snapshots WHERE tenant_id=?", (tenant_id,))
            db.execute(
                "UPDATE tenants SET status='deleted' WHERE tenant_id=?",
                (tenant_id,),
            )
            return {"records_deleted": int(rec_count), "snapshots_deleted": int(snap_count)}

    def prune_expired(self, now: float | None = None) -> dict[str, int]:
        ts = time.time() if now is None else now
        with self.transaction() as db:
            r_del = db.execute("DELETE FROM tenant_records WHERE expires_at<=?", (ts,)).rowcount
            t_del = db.execute("DELETE FROM revoked_tokens WHERE expires_at<=?", (ts,)).rowcount
            s_del = db.execute(
                """DELETE FROM tenant_snapshots WHERE (tenant_id, snapshot_hash) NOT IN (
                       SELECT tenant_id, snapshot_hash FROM tenant_records
                   )"""
            ).rowcount
            return {
                "expired_records": int(r_del),
                "expired_revocations": int(t_del),
                "orphan_snapshots": int(s_del),
            }

    def append_audit(
        self,
        *,
        correlation_id: str,
        tenant_id: str,
        actor_hash: str,
        roles: frozenset[str] | list[str],
        mfa_verified: bool,
        action: str,
        resource_type: str,
        outcome: str,
        timestamp: str | None = None,
    ) -> str:
        with self.transaction() as db:
            last = db.execute(
                "SELECT entry_hash FROM privileged_audit ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            prev_hash = last["entry_hash"] if last else GENESIS_HASH
            row = {
                "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
                "correlation_id": correlation_id[:64],
                "tenant_id": tenant_id[:64],
                "actor_hash": actor_hash[:64],
                "roles_json": json.dumps(sorted(roles), separators=(",", ":")),
                "mfa_verified": 1 if mfa_verified else 0,
                "action": action[:64],
                "resource_type": resource_type[:64],
                "outcome": outcome[:32],
            }
            entry_hash = _audit_digest(prev_hash, row)
            db.execute(
                """INSERT INTO privileged_audit(
                       timestamp, correlation_id, tenant_id, actor_hash, roles_json,
                       mfa_verified, action, resource_type, outcome, prev_hash, entry_hash
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    row["timestamp"],
                    row["correlation_id"],
                    row["tenant_id"],
                    row["actor_hash"],
                    row["roles_json"],
                    row["mfa_verified"],
                    row["action"],
                    row["resource_type"],
                    row["outcome"],
                    prev_hash,
                    entry_hash,
                ),
            )
            return entry_hash

    def verify_audit_chain(self) -> tuple[bool, int, str | None]:
        """Verify SHA-256 continuity across the entire privileged_audit table."""
        with self.transaction() as db:
            rows = db.execute("SELECT * FROM privileged_audit ORDER BY seq ASC").fetchall()
        expected_prev = GENESIS_HASH
        for row in rows:
            if row["prev_hash"] != expected_prev:
                return False, len(rows), f"prev_hash mismatch at seq={row['seq']}"
            recomputed = _audit_digest(expected_prev, dict(row))
            if row["entry_hash"] != recomputed:
                return False, len(rows), f"entry_hash mismatch at seq={row['seq']}"
            expected_prev = row["entry_hash"]
        return True, len(rows), None

    def list_audit(self, tenant_id: str, limit: int = 100) -> list[dict[str, Any]]:
        capped = max(1, min(limit, 500))
        with self.transaction() as db:
            rows = db.execute(
                """SELECT seq, timestamp, correlation_id, tenant_id, actor_hash, roles_json,
                          mfa_verified, action, resource_type, outcome, prev_hash, entry_hash
                   FROM privileged_audit WHERE tenant_id=? ORDER BY seq DESC LIMIT ?""",
                (tenant_id, capped),
            ).fetchall()
            return [dict(r) for r in rows]
