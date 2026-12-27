"""Institutional multi-tenant API router (OIDC + MFA + RBAC + TenantStore)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from backend.security.identity import AuthError, IdentityPrincipal, JWKSVerifier, authorize
from backend.services.tenant_store import TenantStore

router = APIRouter(prefix="/institutional", tags=["Institutional Identity"])
bearer = HTTPBearer(auto_error=False)


class SnapshotPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_hash: str = Field(min_length=1, max_length=128)
    graph: dict[str, Any]
    display_name: str = Field(default="Institution", min_length=1, max_length=120)


class RecordPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_id: str | None = Field(default=None, min_length=1, max_length=96)
    kind: str = Field(pattern=r"^(simulation|investigation|report)$")
    snapshot_hash: str = Field(min_length=1, max_length=128)
    data: dict[str, Any]


def _verifier(request: Request) -> JWKSVerifier:
    v = getattr(request.app.state, "oidc_verifier", None)
    if v is None:
        raise HTTPException(503, "Institutional authentication not configured")
    return v


def _store(request: Request) -> TenantStore:
    s = getattr(request.app.state, "tenant_store", None)
    if s is None:
        raise HTTPException(503, "Tenant store not configured")
    return s


def _audit(
    store: TenantStore,
    request: Request,
    principal: IdentityPrincipal,
    action: str,
    resource_type: str,
    outcome: str,
) -> None:
    store.append_audit(
        correlation_id=getattr(request.state, "id", uuid4().hex),
        tenant_id=principal.tenant_id,
        actor_hash=principal.actor_hash,
        roles=principal.roles,
        mfa_verified=principal.mfa_verified,
        action=action,
        resource_type=resource_type,
        outcome=outcome,
    )


def current_principal(
    request: Request,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> IdentityPrincipal:
    verifier = _verifier(request)
    store = _store(request)
    try:
        principal = verifier.verify(creds.credentials if creds else None)
    except AuthError as exc:
        raise HTTPException(exc.status_code, exc.detail) from None
    quota = getattr(request.app.state, "identity_quota", None)
    if quota is not None and not quota.consume(
        tenant_id=principal.tenant_id, principal_id=principal.actor_hash
    ):
        raise HTTPException(429, "Identity budget exhausted")
    if store.is_jti_revoked(principal.jti):
        raise HTTPException(401, "Token revoked")
    if store.tenant_disabled(principal.tenant_id):
        raise HTTPException(403, "Tenant is not active")
    return principal


def _require(
    store: TenantStore,
    request: Request,
    principal: IdentityPrincipal,
    permission: str,
    *,
    resource_tenant_id: str | None = None,
    action: str,
    resource_type: str,
) -> None:
    try:
        authorize(principal, permission, resource_tenant_id=resource_tenant_id)
    except AuthError as exc:
        _audit(store, request, principal, action, resource_type, "denied")
        raise HTTPException(exc.status_code, exc.detail) from None


Principal = Annotated[IdentityPrincipal, Depends(current_principal)]


@router.get("/me")
def me(principal: Principal) -> dict[str, Any]:
    return {
        "sub": principal.sub,
        "tenant_id": principal.tenant_id,
        "roles": sorted(principal.roles),
        "permissions": sorted(principal.permissions),
        "mfa_verified": principal.mfa_verified,
        "auth_mode": principal.auth_mode,
        "exp": principal.exp,
    }


@router.post("/logout", status_code=204)
def logout(request: Request, principal: Principal) -> Response:
    store = _store(request)
    store.revoke_jti(principal.jti, principal.tenant_id, float(principal.exp), "logout")
    _audit(store, request, principal, "session:logout", "session", "accepted")
    return Response(status_code=204)


@router.post("/snapshots", status_code=201)
def create_snapshot(request: Request, payload: SnapshotPayload, principal: Principal) -> dict[str, Any]:
    store = _store(request)
    _require(store, request, principal, "dataset:write", action="snapshot:write", resource_type="snapshot")
    import json

    try:
        store.register_tenant(principal.tenant_id, payload.display_name)
    except PermissionError:
        _audit(store, request, principal, "snapshot:write", "snapshot", "denied")
        raise HTTPException(403, "Tenant is not active") from None
    if not store.put_snapshot(principal.tenant_id, payload.snapshot_hash, json.dumps(payload.graph)):
        raise HTTPException(409, "Snapshot already exists")
    _audit(store, request, principal, "snapshot:write", "snapshot", "accepted")
    return {"tenant_id": principal.tenant_id, "snapshot_hash": payload.snapshot_hash}


@router.post("/records", status_code=201)
def create_record(request: Request, payload: RecordPayload, principal: Principal) -> dict[str, Any]:
    store = _store(request)
    _require(store, request, principal, "record:create", action=f"record:write:{payload.kind}", resource_type="record")
    if store.get_snapshot(principal.tenant_id, payload.snapshot_hash) is None:
        raise HTTPException(404, "Snapshot unavailable in tenant")
    record_id = payload.record_id or uuid4().hex
    created = store.put_record(
        principal.tenant_id,
        record_id,
        principal.actor_hash,
        payload.kind,
        payload.snapshot_hash,
        payload.data,
    )
    if not created:
        raise HTTPException(409, "Record already exists")
    _audit(store, request, principal, f"record:write:{payload.kind}", "record", "accepted")
    return {"tenant_id": principal.tenant_id, "record_id": record_id, "kind": payload.kind}


@router.get("/records")
def list_records(
    request: Request, principal: Principal,
    kind: str | None = Query(None, pattern=r"^(simulation|investigation|report|export_log)$"),
    limit: int = Query(100, ge=1, le=100), offset: int = Query(0, ge=0, le=100000),
) -> dict[str, Any]:
    store = _store(request)
    _require(store, request, principal, "dataset:read", action="record:list", resource_type="record")
    records = store.list_records(principal.tenant_id, kind=kind, metadata_only=True, limit=limit, offset=offset)
    return {"tenant_id": principal.tenant_id, "records": records}


@router.get("/records/{record_id}")
def get_record(request: Request, record_id: str, principal: Principal) -> dict[str, Any]:
    store = _store(request)
    _require(store, request, principal, "dataset:read", action="record:read", resource_type="record")
    row = store.get_record(principal.tenant_id, record_id)
    if row is None:
        raise HTTPException(404, "Record unavailable")
    return {key: value for key, value in row.items() if key != "owner_sub"}


@router.get("/export")
def export_data(request: Request, principal: Principal) -> dict[str, Any]:
    store = _store(request)
    _require(store, request, principal, "tenant:export", action="tenant:export", resource_type="tenant")
    _audit(store, request, principal, "tenant:export", "tenant", "accepted")
    return store.export_tenant_data(principal.tenant_id)


@router.delete("/data")
def delete_data(request: Request, principal: Principal) -> dict[str, Any]:
    store = _store(request)
    _require(store, request, principal, "tenant:delete", action="tenant:delete", resource_type="tenant")
    result = store.delete_tenant_data(principal.tenant_id)
    _audit(store, request, principal, "tenant:delete", "tenant", "accepted")
    return {"tenant_id": principal.tenant_id, **result}


@router.get("/audit")
def get_audit(request: Request, principal: Principal, limit: int = 100) -> dict[str, Any]:
    store = _store(request)
    _require(store, request, principal, "audit:read", action="audit:read", resource_type="audit")
    ok, count, issue = store.verify_audit_chain()
    return {
        "tenant_id": principal.tenant_id,
        "chain_valid": ok,
        "chain_entries": count,
        "chain_issue": issue,
        "events": store.list_audit(principal.tenant_id, limit=limit),
    }
