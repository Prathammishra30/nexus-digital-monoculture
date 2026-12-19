#!/usr/bin/env python3
"""Verify integrity of the SHA-256 hash-chained TenantStore privileged_audit table."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from backend.services.tenant_store import TenantStore


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.verify_audit_chain <path-to-institutional.sqlite3>")
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(json.dumps({"valid": False, "error": "file_not_found"}))
        return 1
    store = TenantStore(path)
    try:
        ok, count, issue = store.verify_audit_chain()
        print(json.dumps({"valid": ok, "entries": count, "issue": issue}))
        return 0 if ok else 1
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
