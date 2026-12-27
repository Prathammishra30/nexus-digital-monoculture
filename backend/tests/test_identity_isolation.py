"""Security & isolation tests for OIDC/JWKS, MFA, RBAC, TenantStore, and /institutional/* API."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sqlite3
import struct
import time
from contextlib import closing

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.institutional import router as institutional_router
from backend.security.identity import (
    AuthError,
    JWKSVerifier,
    OIDCConfig,
    authorize,
    verify_totp,
)
from backend.security.local_idp import LocalOIDCHarness
from backend.services.gateway import Gateway
from backend.services.tenant_store import TenantStore


def _make_totp(secret_b32: str, ts: float) -> str:
    padded = secret_b32 + "=" * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int(ts // 30)
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    pos = mac[-1] & 0x0F
    val = (struct.unpack(">I", mac[pos : pos + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{val:06d}"


def test_totp_rfc6238_constant_time():
    secret = "JBSWY3DPEHPK3PXP"  # pragma: allowlist secret
    now = 1_700_000_000.0
    code = _make_totp(secret, now)
    assert verify_totp(secret, code, now=now) is True
    assert verify_totp(secret, _make_totp(secret, now - 30), now=now, window=1) is True
    assert verify_totp(secret, _make_totp(secret, now - 120), now=now, window=1) is False
    assert verify_totp(secret, "abcdef", now=now) is False


def test_oidc_jwks_rs256_eddsa_rotation_and_attacks():
    idp = LocalOIDCHarness(audience="nexus-api")
    issuer, jwks_uri = idp.start_http()
    try:
        verifier = JWKSVerifier(
            OIDCConfig(
                issuer=issuer,
                audience="nexus-api",
                jwks_uri=jwks_uri,
                allow_loopback_http=True,
                min_refresh_interval_seconds=0.0,
            )
        )
        # Valid RS256 token
        tok = idp.mint(sub="alice", tenant_id="bank-a", roles=["analyst"], mfa=False)
        principal = verifier.verify(tok)
        assert principal.tenant_id == "bank-a"
        assert principal.mfa_verified is False

        # Key rotation to EdDSA
        new_kid = idp.rotate_key("EdDSA")
        ed_tok = idp.mint(sub="bob", tenant_id="bank-b", roles=["tenant_admin"], mfa=True, kid=new_kid)
        p2 = verifier.verify(ed_tok)
        assert p2.tenant_id == "bank-b" and p2.mfa_verified is True

        # Reject expired token
        with pytest.raises(AuthError):
            verifier.verify(idp.mint(ttl=-120))

        # Reject wrong issuer / audience
        with pytest.raises(AuthError):
            verifier.verify(idp.mint(issuer="https://evil.invalid"))
        with pytest.raises(AuthError):
            verifier.verify(idp.mint(audience="other-api"))

        # Reject missing tenant claim
        with pytest.raises(AuthError):
            verifier.verify(idp.mint(extra_claims={"tenant_id": ""}))

        # Reject alg:none attack
        h = base64.urlsafe_b64encode(b'{"alg":"none","kid":"x"}').rstrip(b"=").decode()
        p = base64.urlsafe_b64encode(
            json.dumps({"iss": issuer, "aud": "nexus-api", "sub": "x", "tenant_id": "bank-a", "jti": "j", "iat": int(time.time()), "exp": int(time.time()) + 60}).encode()
        ).rstrip(b"=").decode()
        with pytest.raises(AuthError):
            verifier.verify(f"{h}.{p}.")

        # Reject HS256 algorithm confusion attack
        h_hs = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "kid": new_kid}).encode()).rstrip(b"=").decode()
        with pytest.raises(AuthError):
            verifier.verify(f"{h_hs}.{p}.AAAA")

        # Reject tampered signature
        parts = ed_tok.split(".")
        bad_sig = ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
        with pytest.raises(AuthError):
            verifier.verify(f"{parts[0]}.{parts[1]}.{bad_sig}")
    finally:
        idp.stop_http()


def test_institutional_api_rbac_mfa_revocation_and_tenant_isolation(tmp_path):
    idp = LocalOIDCHarness(audience="nexus-api")
    issuer, jwks_uri = idp.start_http()
    store = TenantStore(tmp_path / "institutional.sqlite3", key=os.urandom(32))
    app = FastAPI()
    app.state.oidc_verifier = JWKSVerifier(
        OIDCConfig(issuer=issuer, audience="nexus-api", jwks_uri=jwks_uri, allow_loopback_http=True),
        revocation_check=store.is_jti_revoked,
    )
    app.state.tenant_store = store
    app.include_router(institutional_router, prefix="/api/v1")
    client = TestClient(app)
    try:
        # Anonymous refused
        assert client.get("/api/v1/institutional/me").status_code == 401

        bank_a_admin_no_mfa = idp.mint(sub="a-admin", tenant_id="bank-alpha", roles=["tenant_admin"], mfa=False)
        bank_a_admin_mfa = idp.mint(sub="a-admin", tenant_id="bank-alpha", roles=["tenant_admin"], mfa=True)
        bank_a_viewer = idp.mint(sub="a-view", tenant_id="bank-alpha", roles=["viewer"], mfa=True)
        bank_a_analyst = idp.mint(sub="a-ana", tenant_id="bank-alpha", roles=["analyst"], mfa=True)
        bank_b_admin_mfa = idp.mint(sub="b-admin", tenant_id="bank-beta", roles=["tenant_admin"], mfa=True)
        platform_op = idp.mint(sub="ops", tenant_id="platform", roles=["platform_operator"], mfa=True)

        # Privileged write without MFA refused
        r = client.post(
            "/api/v1/institutional/snapshots",
            headers={"Authorization": f"Bearer {bank_a_admin_no_mfa}"},
            json={"snapshot_hash": "hash-a1", "graph": {"nodes": []}, "display_name": "Alpha"},
        )
        assert r.status_code == 403

        # Viewer & Analyst cannot write snapshots
        for tok in (bank_a_viewer, bank_a_analyst, platform_op):
            resp = client.post(
                "/api/v1/institutional/snapshots",
                headers={"Authorization": f"Bearer {tok}"},
                json={"snapshot_hash": "hash-a1", "graph": {"nodes": []}, "display_name": "Alpha"},
            )
            assert resp.status_code == 403

        # Bank A admin with MFA succeeds
        assert client.post(
            "/api/v1/institutional/snapshots",
            headers={"Authorization": f"Bearer {bank_a_admin_mfa}"},
            json={"snapshot_hash": "hash-a1", "graph": {"nodes": ["n1"]}, "display_name": "Bank Alpha"},
        ).status_code == 201

        # Create Bank A record
        rec = client.post(
            "/api/v1/institutional/records",
            headers={"Authorization": f"Bearer {bank_a_analyst}"},
            json={"record_id": "sim-secret-a", "kind": "simulation", "snapshot_hash": "hash-a1", "data": {"impact": 60}},
        )
        assert rec.status_code == 201
        records_url = "/api/v1/institutional/records"
        payload = {"record_id": "sim-secret-a", "kind": "report", "snapshot_hash": "hash-a1", "data": {}}
        analyst = {"Authorization": f"Bearer {bank_a_analyst}"}
        viewer_headers = {"Authorization": f"Bearer {bank_a_viewer}"}
        assert client.post(records_url, headers=viewer_headers, json=payload).status_code == 403
        assert client.post(records_url, headers=analyst, json=payload).status_code == 409
        for field in ("tenant_id", "owner_sub", "expires_at", "roles"):
            assert client.post(records_url, headers=analyst, json={**payload, field: "x"}).status_code == 422

        # Confirm that the owning tenant can read the same record.
        viewer = {"Authorization": f"Bearer {bank_a_viewer}"}
        identity = client.get("/api/v1/institutional/me", headers=viewer)
        assert identity.status_code == 200 and identity.json()["tenant_id"] == "bank-alpha"
        records = client.get("/api/v1/institutional/records", headers=viewer)
        assert records.status_code == 200
        assert "data" not in records.json()["records"][0]
        assert client.get(records_url, headers=viewer, params={"limit": 101}).status_code == 422
        assert client.get(records_url, headers=viewer, params={"offset": -1}).status_code == 422
        page = client.get(records_url, headers=viewer, params={"kind": "simulation", "limit": 1, "offset": 1})
        assert page.status_code == 200 and page.json()["records"] == []
        assert [row["record_id"] for row in records.json()["records"]] == ["sim-secret-a"]
        detail = client.get("/api/v1/institutional/records/sim-secret-a", headers=viewer)
        assert detail.status_code == 200 and detail.json()["record_id"] == "sim-secret-a"

        assert "owner_sub" not in detail.json()
        assert detail.json()["data"] == {"impact": 60}

        with store.transaction() as db:
            db.execute("UPDATE tenants SET status='suspended' WHERE tenant_id=?", ("bank-alpha",))
        assert client.get(records_url, headers=viewer).status_code == 403
        assert client.get(records_url + "/sim-secret-a", headers=viewer).status_code == 403
        with store.transaction() as db:
            db.execute("UPDATE tenants SET status='active' WHERE tenant_id=?", ("bank-alpha",))

        # Bank B cannot read Bank A's record (404 without existence leak)
        assert client.get(
            "/api/v1/institutional/records/sim-secret-a",
            headers={"Authorization": f"Bearer {bank_b_admin_mfa}"},
        ).status_code == 404

        # Platform operator cannot read Bank A's records or export
        assert client.get(
            "/api/v1/institutional/records",
            headers={"Authorization": f"Bearer {platform_op}"},
        ).status_code == 403
        assert client.get(
            "/api/v1/institutional/export",
            headers={"Authorization": f"Bearer {platform_op}"},
        ).status_code == 403

        # Bank B export contains zero Bank A data
        b_export = client.get(
            "/api/v1/institutional/export",
            headers={"Authorization": f"Bearer {bank_b_admin_mfa}"},
        ).json()
        assert b_export["records"] == [] and b_export["snapshots"] == []

        # Bank A export contains Bank A data only
        a_export = client.get(
            "/api/v1/institutional/export",
            headers={"Authorization": f"Bearer {bank_a_admin_mfa}"},
        ).json()
        assert len(a_export["records"]) == 1 and a_export["records"][0]["record_id"] == "sim-secret-a"

        # Audit chain valid & tenant-scoped
        audit_a = client.get(
            "/api/v1/institutional/audit",
            headers={"Authorization": f"Bearer {bank_a_admin_mfa}"},
        ).json()
        assert audit_a["chain_valid"] is True and audit_a["chain_entries"] >= 4
        assert all(ev["tenant_id"] == "bank-alpha" for ev in audit_a["events"])

        # Tampering audit chain is detected
        with closing(sqlite3.connect(store.path)) as conn:
            conn.execute("UPDATE privileged_audit SET outcome='forged' WHERE seq=1")
            conn.commit()
        ok, _, issue = store.verify_audit_chain()
        assert ok is False and issue is not None

        # Logout revokes token durably
        assert client.post(
            "/api/v1/institutional/logout",
            headers={"Authorization": f"Bearer {bank_a_viewer}"},
        ).status_code == 204
        assert client.get(
            "/api/v1/institutional/me",
            headers={"Authorization": f"Bearer {bank_a_viewer}"},
        ).status_code == 401

        # Secure tenant deletion removes Bank A data cleanly and prevents silent resurrection
        deleted = client.delete(
            "/api/v1/institutional/data",
            headers={"Authorization": f"Bearer {bank_a_admin_mfa}"},
        ).json()
        assert deleted["records_deleted"] == 1 and deleted["snapshots_deleted"] == 1
        assert store.get_record("bank-alpha", "sim-secret-a") is None
        assert client.post(
            "/api/v1/institutional/snapshots",
            headers={"Authorization": f"Bearer {bank_a_admin_mfa}"},
            json={"snapshot_hash": "hash-a2", "graph": {"nodes": []}, "display_name": "Alpha"},
        ).status_code == 403
    finally:
        store.close()
        idp.stop_http()


def test_gateway_tenant_cache_isolation():
    gw = Gateway("LOCAL_DEMO")
    t1 = gw.issue()
    t2 = gw.issue()
    s1 = gw.sessions[t1]
    s2 = gw.sessions[t2]
    s1.tenant_id = "bank-alpha"
    s2.tenant_id = "bank-beta"
    r1 = gw.execute(t1, "graph", {})
    assert ("bank-alpha", s1.graph.snapshot_hash) in gw.tenant_cache
    assert ("bank-beta", s2.graph.snapshot_hash) not in gw.tenant_cache
    r2 = gw.execute(t2, "graph", {})
    assert ("bank-beta", s2.graph.snapshot_hash) in gw.tenant_cache
    assert r1.snapshot_hash == r2.snapshot_hash
    gw.forget(s1)
    assert ("bank-alpha", s1.graph.snapshot_hash) not in gw.tenant_cache
    assert ("bank-beta", s2.graph.snapshot_hash) in gw.tenant_cache


def test_tenant_store_schema_drift_and_retention(tmp_path):
    path = tmp_path / "inst.sqlite3"
    s = TenantStore(path)
    s.register_tenant("t1", "T1", retention_days=1)
    s.put_snapshot("t1", "h1", "{}")
    s.put_record("t1", "r1", "u1", "simulation", "h1", {"ok": True}, ttl_days=1)
    # Force expiry in future prune
    pruned = s.prune_expired(now=time.time() + 10 * 86400)
    assert pruned["expired_records"] == 1 and pruned["orphan_snapshots"] == 1
    s.close()

    with closing(sqlite3.connect(path)) as conn:
        conn.execute("ALTER TABLE tenant_records ADD COLUMN extra TEXT")
        conn.commit()
    with pytest.raises(RuntimeError, match="schema"):
        TenantStore(path)
