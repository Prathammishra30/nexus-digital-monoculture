"""One-use synthetic recovery and optional previous-release compatibility check."""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from contextlib import closing
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from backend.services.gateway import Gateway

# Pinned public Git object for local compatibility rehearsal.
BASE = "1c51b111b966c58ffea03b9478e62a490c526a6a"  # pragma: allowlist secret
AAD = b"nexus-synthetic-v1"
MODE = "PUBLIC_DEMO"


def validate(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Integrity failure")
    if db.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("Broken reference")
    if db.execute("PRAGMA user_version").fetchone() != (1,):
        raise ValueError("Unexpected version")
    counts = [db.execute("SELECT count(*) FROM " + name).fetchone()[0]
              for name in ("sessions", "snapshots", "records")]
    if counts != [1, 1, 1]:
        raise ValueError("Unexpected drill counts")
    return counts


def restore(cipher, data, path):
    plain = cipher.decrypt(data[:12], data[12:], AAD)
    with path.open("xb") as output:
        output.write(plain)
    with closing(sqlite3.connect(path)) as db:
        return validate(db)


def previous(root, target, token):
    archive = root / "previous.zip"
    subprocess.run(["git", "archive", "--format=zip", "-o", archive, BASE], check=True)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(root / "previous")
    # Only the pinned project's synthetic fixture. Never pass the token in argv.
    probe = """
import sys
from backend.services.gateway import Gateway
g = Gateway("PUBLIC_DEMO", sys.argv[1])
token = sys.stdin.read()
try:
    ctx = g.resolve(token)
    if len(ctx.runs) != 1 or len(ctx.graph.edges) != 112:
        raise RuntimeError("Rollback mismatch")
    g.revoke(token)
finally:
    g.ledger.close()
"""
    subprocess.run([sys.executable, "-c", probe, target], input=token, text=True,
                   cwd=root / "previous", check=True, timeout=60,
                   env={**os.environ, "PYTHONPATH": "", "NEXUS_PLANNER": "offline",
                        "GEMINI_API_KEY": "", "NEXUS_STATE_DIR": str(target)})


def drill(rollback=False):
    if not __debug__:
        raise RuntimeError("Use normal Python validation")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        gateway = Gateway(MODE, root / "source")
        try:
            token = gateway.issue()
            run = gateway.execute(token, "simulate_dependency_failure",
                                  {"failed_dependency_ids": ["vendor:shared-tsp-c"]})
            assert run.findings["criticality_weighted_impact"] == 60
            source = gateway.ledger.path
            with closing(sqlite3.connect(source)) as db, closing(
                sqlite3.connect(root / "copy")
            ) as copy:
                db.backup(copy)
                copy.execute("PRAGMA journal_mode=DELETE")
                validate(copy)
        finally:
            gateway.ledger.close()
        cipher = AESGCM(AESGCM.generate_key(bit_length=256))
        nonce = os.urandom(12)
        backup = root / "snapshot.enc"
        backup.write_bytes(nonce + cipher.encrypt(nonce, (root / "copy").read_bytes(), AAD))
        blob = backup.read_bytes()
        try:
            restore(cipher, blob[:-1] + bytes([blob[-1] ^ 1]), root / "bad")
        except InvalidTag:
            assert not (root / "bad").exists()
        else:
            raise RuntimeError("Tampering accepted")
        target = root / "recovered"
        target.mkdir(mode=0o700)
        start = time.perf_counter()
        counts = restore(cipher, blob, target / source.name)
        recovered = Gateway(MODE, target)
        try:
            ctx = recovered.resolve(token)
            assert run.simulation_id in ctx.runs
            assert ctx.graph.snapshot_hash == run.snapshot_hash
            elapsed = round(1000 * (time.perf_counter() - start), 2)
            if not rollback:
                recovered.revoke(token)
        finally:
            recovered.ledger.close()
        if rollback:
            previous(root, target, token)
        with closing(sqlite3.connect(target / source.name)) as db:
            assert db.execute("SELECT count(*) FROM records").fetchone() == (0,)
        return dict(counts=counts, tampering_rejected=True, restore_ms=elapsed,
                    cascade_deleted=True, rollback=BASE if rollback else None)


if __name__ == "__main__":
    print(json.dumps(drill("--rollback" in sys.argv)))
