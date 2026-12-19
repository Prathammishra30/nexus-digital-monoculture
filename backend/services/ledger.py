"""Single-worker SQLite ledger for short-lived, server-issued synthetic sessions."""

import hashlib
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from fastapi import HTTPException

VERSION = 1
CAPS = {"runs": 6, "investigations": 4, "experiments": 3}
SCHEMA = (
    """CREATE TABLE snapshots (
        hash TEXT PRIMARY KEY, graph TEXT NOT NULL
    )""",
    """CREATE TABLE sessions (
        owner TEXT PRIMARY KEY, digest BLOB UNIQUE NOT NULL, dataset TEXT NOT NULL,
        snapshot TEXT NOT NULL REFERENCES snapshots(hash), expires REAL NOT NULL,
        revision INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE records (
        seq INTEGER PRIMARY KEY, owner TEXT NOT NULL REFERENCES sessions(owner) ON DELETE CASCADE,
        kind TEXT NOT NULL CHECK(kind IN ('runs','investigations','experiments')),
        record_id TEXT NOT NULL, data TEXT NOT NULL, modified TEXT,
        replay_key TEXT, fingerprint TEXT, created REAL NOT NULL,
        UNIQUE(owner,kind,record_id), UNIQUE(owner,replay_key)
    )""",
)


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def encode(data):
    # Provider-selected text may echo user input. Keep only the independently
    # resolved graph target and structured intent kind/duration in durable reports.
    def safe(obj):
        if isinstance(obj, dict):
            obj = {
                k: safe(v)
                for k, v in obj.items()
                if k.lower()
                not in {
                    "question",
                    "prompt",
                    "authorization",
                    "access_token",
                    "api_key",
                    "password",
                }
            }
            if isinstance(obj.get("intent"), dict):
                obj["intent"]["target"] = None
            return obj
        if isinstance(obj, (list, tuple)):
            return [safe(v) for v in obj]
        if isinstance(obj, str) and re.search(
            r"(?i)bearer\s+|(?:password|token|api_key)=|ghp_[A-Za-z0-9]{20,}", obj
        ):
            return "[REDACTED]"
        return obj

    return json.dumps(safe(data), allow_nan=False, separators=(",", ":"))


class Ledger:
    def __init__(self, directory, mode):
        directory = Path(directory)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = directory / (mode.lower() + ".sqlite3")
        self._lock = Lock()
        self._db = None
        try:
            self.migrate()
        except Exception:
            self.close()
            raise

    def migrate(self):
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for ddl in SCHEMA:
                    db.execute(ddl)
                db.execute("PRAGMA user_version=1")
            elif version != VERSION:
                raise RuntimeError("Unsupported NEXUS ledger version")
            schema = dict(db.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='table'"
            ))
            for ddl in SCHEMA:
                if schema.get(ddl.split()[2]) != ddl:
                    raise RuntimeError("Unexpected ledger schema")
            if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise RuntimeError("Ledger relationship failure")
            self.prune(db)

    def close(self):
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None

    @contextmanager
    def transaction(self):
        # No engine or provider work inside this short, serialized transaction.
        if not self._lock.acquire(timeout=1):
            raise sqlite3.OperationalError("Storage busy")
        try:
            if self._db is None:
                db = sqlite3.connect(self.path, timeout=1, check_same_thread=False)
                try:
                    db.row_factory = sqlite3.Row
                    db.execute("PRAGMA foreign_keys=ON")
                    db.execute("PRAGMA secure_delete=ON")
                    db.execute("PRAGMA journal_mode=WAL")
                    db.execute("PRAGMA synchronous=FULL")
                except Exception:
                    db.close()
                    raise
                self._db = db
            with self._db as db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            self._lock.release()

    @staticmethod
    def prune(db):
        db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
        db.execute(
            "DELETE FROM snapshots WHERE hash NOT IN (SELECT snapshot FROM sessions)"
        )

    def ready(self):
        try:
            with self.transaction() as db:
                db.execute("SELECT 1 FROM records LIMIT 1")
                return db.execute("PRAGMA user_version").fetchone()[0] == VERSION
        except sqlite3.Error:
            return False

    def create(self, token, ctx):
        serialized = ctx.graph.model_dump_json()
        with self.transaction() as db:
            self.prune(db)
            if db.execute("SELECT count(*) FROM sessions").fetchone()[0] >= 32:
                raise HTTPException(429)
            db.execute(
                "INSERT OR IGNORE INTO snapshots VALUES (?,?)",
                (ctx.graph.snapshot_hash, serialized),
            )
            db.execute(
                "INSERT INTO sessions(owner,digest,dataset,snapshot,expires) VALUES (?,?,?,?,?)",
                (
                    ctx.owner,
                    digest(token),
                    ctx.dataset,
                    ctx.graph.snapshot_hash,
                    time.time() + ctx.expires - time.monotonic(),
                ),
            )

    def restore(self, token):
        with self.transaction() as db:
            row = db.execute(
                """SELECT s.*,g.graph FROM sessions s JOIN snapshots g ON s.snapshot=g.hash
                   WHERE s.digest=? AND s.expires>?""",
                (digest(token), time.time()),
            ).fetchone()
            if row is None:
                return None
            records = db.execute(
                "SELECT * FROM records WHERE owner=? ORDER BY seq", (row["owner"],)
            ).fetchall()
        return row, records

    def append(self, ctx, kind, record_id, data, modified, replay):
        payload = encode(data)
        graph = modified.model_dump_json() if modified else None
        key, fingerprint = replay or (None, None)
        with self.transaction() as db:
            changed = db.execute(
                """UPDATE sessions SET revision=revision+1
                   WHERE owner=? AND revision=? AND snapshot=? AND expires>?""",
                (ctx.owner, ctx.revision, ctx.graph.snapshot_hash, time.time()),
            )
            if changed.rowcount != 1:
                raise HTTPException(409)
            db.execute(
                """INSERT INTO records(owner,kind,record_id,data,modified,replay_key,fingerprint,created)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (
                    ctx.owner,
                    kind,
                    record_id,
                    payload,
                    graph,
                    key,
                    fingerprint,
                    time.time(),
                ),
            )
            db.execute(
                """DELETE FROM records WHERE seq IN (
                   SELECT seq FROM records WHERE owner=? AND kind=?
                   ORDER BY seq DESC LIMIT -1 OFFSET ?)""",
                (ctx.owner, kind, CAPS[kind]),
            )
        ctx.revision += 1

    def delete(self, owner):
        with self.transaction() as db:
            db.execute("DELETE FROM sessions WHERE owner=?", (owner,))
            self.prune(db)
