"""Standards-based OIDC / JWT / JWKS verification, MFA checks, RBAC, and tenant guards.

Uses ``cryptography`` (already locked in requirements-phase4a.lock) and Python stdlib
so zero new third-party authentication dependencies are introduced.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import struct
import threading
import time
from typing import Any, Callable, Mapping
from urllib.parse import urlparse

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from pydantic import BaseModel, ConfigDict, Field

ALLOWED_ALGS = frozenset({"RS256", "ES256", "EdDSA"})
MFA_AMR_VALUES = frozenset({"mfa", "otp", "totp", "hwk", "swk", "fido", "webauthn", "user"})
MFA_ACR_VALUES = frozenset({"urn:nexus:aal2", "urn:nexus:aal3", "phr", "phrh", "aal2", "aal3"})

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "viewer": frozenset({"dataset:read", "evidence:read", "regulatory:read", "report:read"}),
    "analyst": frozenset(
        {
            "dataset:read",
            "simulation:execute",
            "record:create",
            "mitigation:execute",
            "investigation:read",
            "evidence:read",
            "regulatory:read",
            "report:read",
            "mirror:read",
            "oracle:rank",
        }
    ),
    "risk_officer": frozenset(
        {
            "dataset:read",
            "dataset:write",
            "simulation:execute",
            "record:create",
            "mitigation:execute",
            "investigation:read",
            "evidence:read",
            "regulatory:read",
            "report:read",
            "mirror:read",
            "mirror:experiment",
            "oracle:rank",
            "tenant:export",
        }
    ),
    "compliance_officer": frozenset(
        {
            "dataset:read",
            "evidence:read",
            "regulatory:read",
            "report:read",
            "audit:read",
            "tenant:export",
        }
    ),
    "tenant_admin": frozenset(
        {
            "dataset:read",
            "dataset:write",
            "simulation:execute",
            "record:create",
            "mitigation:execute",
            "investigation:read",
            "evidence:read",
            "regulatory:read",
            "report:read",
            "mirror:read",
            "mirror:experiment",
            "oracle:rank",
            "audit:read",
            "tenant:export",
            "tenant:delete",
            "tenant:admin",
        }
    ),
    # Platform operator gets operational telemetry & audit metadata only — never cross-tenant bank data.
    "platform_operator": frozenset({"metrics:read", "audit:read_system"}),
}

PRIVILEGED_PERMISSIONS: frozenset[str] = frozenset(
    {
        "dataset:write",
        "tenant:export",
        "tenant:delete",
        "tenant:admin",
        "audit:read",
        "audit:read_system",
        "metrics:read",
        "mirror:experiment",
    }
)


class AuthError(Exception):
    """Raised when identity verification, MFA, RBAC, or tenant checks fail."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class IdentityPrincipal(BaseModel):
    """Verified institutional identity bound to a single tenant."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sub: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    roles: frozenset[str]
    permissions: frozenset[str]
    mfa_verified: bool
    jti: str = Field(min_length=1, max_length=128)
    iss: str
    aud: str
    exp: int
    auth_mode: str = "oidc"
    actor_hash: str = ""


class OIDCConfig(BaseModel):
    """Configuration for standards-based OIDC / JWT validation."""

    model_config = ConfigDict(frozen=True)

    issuer: str = Field(min_length=8)
    audience: str = Field(min_length=1)
    jwks_uri: str = Field(min_length=8)
    clock_skew_seconds: int = Field(default=30, ge=0, le=120)
    jwks_ttl_seconds: int = Field(default=300, ge=10, le=3600)
    min_refresh_interval_seconds: float = Field(default=5.0, ge=0.0, le=60.0)
    tenant_claim: str = "tenant_id"
    roles_claim: str = "roles"
    allow_loopback_http: bool = False
    require_mfa_for_privileged: bool = True

    def validate_endpoints(self) -> None:
        for url in (self.issuer, self.jwks_uri):
            parsed = urlparse(url)
            if parsed.username is not None or parsed.password is not None or parsed.fragment or parsed.query:
                raise ValueError("Use credential-free identity endpoints")
            if parsed.scheme == "https" and parsed.hostname:
                continue
            if (
                self.allow_loopback_http
                and parsed.scheme == "http"
                and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
            ):
                continue
            raise ValueError("OIDC issuer and JWKS endpoints must use HTTPS")


def _b64url_decode(segment: str) -> bytes:
    if not segment or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for ch in segment):  # pragma: allowlist secret
        raise AuthError(401, "Malformed token encoding")
    pad = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + pad)


def _b64url_int(value: str) -> int:
    return int.from_bytes(_b64url_decode(value), "big")


def _jwk_to_public_key(jwk: Mapping[str, Any]):
    kty = jwk.get("kty")
    if kty == "RSA":
        n = _b64url_int(jwk["n"])
        e = _b64url_int(jwk["e"])
        if n.bit_length() < 2048:
            raise AuthError(401, "Unsupported RSA key length")
        return rsa.RSAPublicNumbers(e, n).public_key(), {"RS256"}
    if kty == "EC" and jwk.get("crv") == "P-256":
        x = _b64url_int(jwk["x"])
        y = _b64url_int(jwk["y"])
        return ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key(), {"ES256"}
    if kty == "OKP" and jwk.get("crv") == "Ed25519":
        return ed25519.Ed25519PublicKey.from_public_bytes(_b64url_decode(jwk["x"])), {"EdDSA"}
    raise AuthError(401, "Unsupported JWK key type")


def _verify_signature(alg: str, key, allowed_algs: set[str], signing_input: bytes, signature: bytes) -> None:
    if alg not in allowed_algs:
        raise AuthError(401, "Algorithm does not match key")
    try:
        if alg == "RS256":
            key.verify(signature, signing_input, padding.PKCS1v15(), hashes.SHA256())
        elif alg == "ES256":
            if len(signature) != 64:
                raise AuthError(401, "Invalid ES256 signature length")
            r = int.from_bytes(signature[:32], "big")
            s = int.from_bytes(signature[32:], "big")
            key.verify(encode_dss_signature(r, s), signing_input, ec.ECDSA(hashes.SHA256()))
        elif alg == "EdDSA":
            key.verify(signature, signing_input)
        else:
            raise AuthError(401, "Unsupported signing algorithm")
    except InvalidSignature as exc:
        raise AuthError(401, "Invalid token signature") from exc


def _permissions_for_roles(roles: frozenset[str]) -> frozenset[str]:
    perms: set[str] = set()
    for role in roles:
        perms.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return frozenset(perms)


def _has_mfa(claims: Mapping[str, Any]) -> bool:
    amr = claims.get("amr")
    if isinstance(amr, list):
        tokens = {str(item).lower() for item in amr}
        # Require an explicit second-factor / hardware / OTP assertion, never bare password.
        if tokens & (MFA_AMR_VALUES - {"user"}):
            return True
    acr = claims.get("acr")
    if isinstance(acr, str) and acr.lower() in MFA_ACR_VALUES:
        return True
    return False


class JWKSVerifier:
    """Thread-safe JWT/JWKS verifier with bounded caching and single refresh on key rotation."""

    def __init__(
        self,
        config: OIDCConfig,
        *,
        fetcher: Callable[[str], Mapping[str, Any]] | None = None,
        clock: Callable[[], float] | None = None,
        revocation_check: Callable[[str], bool] | None = None,
    ) -> None:
        config.validate_endpoints()
        self.config = config
        self._fetcher = fetcher or self._http_fetch
        self._clock = clock or time.time
        self._revocation_check = revocation_check
        self._lock = threading.Lock()
        self._keys: dict[str, tuple[Any, set[str]]] = {}
        self._expires_at = 0.0
        self._last_refresh = 0.0

    def _http_fetch(self, uri: str) -> Mapping[str, Any]:
        with httpx.Client(timeout=3.0, follow_redirects=False, trust_env=False) as client:
            with client.stream("GET", uri, headers={"Accept": "application/json", "Accept-Encoding": "identity"}) as response:
                response.raise_for_status()
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    raise AuthError(503, "Unexpected identity response encoding")
                body = bytearray()
                for chunk in response.iter_raw(chunk_size=8192):
                    if len(body) + len(chunk) > 262144:
                        raise AuthError(503, "Identity key set too large")
                    body.extend(chunk)
            payload = json.loads(body)
            if not isinstance(payload, dict) or not isinstance(payload.get("keys"), list):
                raise AuthError(503, "Invalid JWKS payload")
            return payload

    def _refresh(self, force: bool = False) -> None:
        now = self._clock()
        if not force and self._keys and now < self._expires_at:
            return
        # Guard against forced refresh floods from bogus kid values.
        if force and self._keys and now - self._last_refresh < self.config.min_refresh_interval_seconds:
            return
        try:
            jwks = self._fetcher(self.config.jwks_uri)
        except AuthError:
            raise
        except Exception as exc:
            raise AuthError(503, "Identity key set unavailable") from exc
        parsed: dict[str, tuple[Any, set[str]]] = {}
        if len(jwks.get("keys", [])) > 128:
            raise AuthError(503, "Too many identity keys")
        for jwk in jwks.get("keys", []):
            if not isinstance(jwk, dict) or jwk.get("use", "sig") != "sig":
                continue
            kid = jwk.get("kid")
            if not isinstance(kid, str) or not kid:
                continue
            parsed[kid] = _jwk_to_public_key(jwk)
        if not parsed:
            raise AuthError(503, "No signing keys available")
        self._keys = parsed
        self._expires_at = now + self.config.jwks_ttl_seconds
        self._last_refresh = now

    def _resolve_key(self, kid: str):
        with self._lock:
            self._refresh(force=False)
            if kid in self._keys:
                return self._keys[kid]
            self._refresh(force=True)
            if kid in self._keys:
                return self._keys[kid]
        raise AuthError(401, "Unknown signing key")

    def verify(self, token: str | None) -> IdentityPrincipal:
        if not token or not isinstance(token, str) or len(token) > 8192:
            raise AuthError(401, "Missing or invalid bearer token")
        parts = token.split(".")
        if len(parts) != 3:
            raise AuthError(401, "Malformed JWT")
        try:
            header = json.loads(_b64url_decode(parts[0]))
            claims = json.loads(_b64url_decode(parts[1]))
            signature = _b64url_decode(parts[2])
        except AuthError:
            raise
        except Exception as exc:
            raise AuthError(401, "Malformed JWT payload") from exc
        if not isinstance(header, dict) or not isinstance(claims, dict):
            raise AuthError(401, "Malformed JWT object")
        alg = header.get("alg")
        if not isinstance(alg, str) or alg not in ALLOWED_ALGS:
            raise AuthError(401, "Unsupported or disallowed JWT algorithm")
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid:
            raise AuthError(401, "Missing JWT key identifier")

        key, allowed_algs = self._resolve_key(kid)
        signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
        _verify_signature(alg, key, allowed_algs, signing_input, signature)

        now = self._clock()
        skew = self.config.clock_skew_seconds
        if claims.get("iss") != self.config.issuer:
            raise AuthError(401, "Invalid token issuer")
        aud = claims.get("aud")
        aud_ok = (isinstance(aud, str) and aud == self.config.audience) or (
            isinstance(aud, list) and self.config.audience in aud
        )
        if not aud_ok:
            raise AuthError(401, "Invalid token audience")

        exp = claims.get("exp")
        iat = claims.get("iat")
        nbf = claims.get("nbf")
        if type(exp) is not int or exp + skew <= now:
            raise AuthError(401, "Token expired")
        if type(iat) is not int or iat - skew > now:
            raise AuthError(401, "Invalid token issue time")
        if nbf is not None and (type(nbf) is not int or nbf - skew > now):
            raise AuthError(401, "Token not yet valid")

        sub = claims.get("sub")
        jti = claims.get("jti")
        tenant_id = claims.get(self.config.tenant_claim)
        if not isinstance(sub, str) or not sub:
            raise AuthError(401, "Missing subject claim")
        if not isinstance(jti, str) or not jti:
            raise AuthError(401, "Missing token identifier")
        if not isinstance(tenant_id, str) or not tenant_id:
            raise AuthError(401, "Missing tenant claim")
        if self._revocation_check and self._revocation_check(jti):
            raise AuthError(401, "Token revoked")

        raw_roles = claims.get(self.config.roles_claim, [])
        if not isinstance(raw_roles, list) or not all(isinstance(r, str) for r in raw_roles):
            raise AuthError(401, "Invalid roles claim")
        roles = frozenset(r for r in raw_roles if r in ROLE_PERMISSIONS)
        if not roles:
            raise AuthError(403, "No recognized roles assigned")

        actor_hash = hashlib.sha256(f"{self.config.issuer}:{sub}".encode()).hexdigest()[:24]
        return IdentityPrincipal(
            sub=sub,
            tenant_id=tenant_id,
            roles=roles,
            permissions=_permissions_for_roles(roles),
            mfa_verified=_has_mfa(claims),
            jti=jti,
            iss=self.config.issuer,
            aud=self.config.audience,
            exp=exp,
            auth_mode="oidc",
            actor_hash=actor_hash,
        )


def authorize(
    principal: IdentityPrincipal,
    permission: str,
    *,
    resource_tenant_id: str | None = None,
    require_mfa: bool | None = None,
) -> None:
    """Enforce tenant isolation, RBAC permission, and MFA requirement for privileged actions."""
    if resource_tenant_id is not None and principal.tenant_id != resource_tenant_id:
        raise AuthError(403, "Cross-tenant access denied")
    if permission not in principal.permissions:
        raise AuthError(403, "Permission denied")
    mfa_needed = (permission in PRIVILEGED_PERMISSIONS) if require_mfa is None else require_mfa
    if mfa_needed and not principal.mfa_verified:
        raise AuthError(403, "Multi-factor authentication required")


def verify_totp(
    secret_b32: str,
    code: str,
    *,
    now: float | None = None,
    step: int = 30,
    digits: int = 6,
    window: int = 1,
) -> bool:
    """RFC 6238 TOTP verification for local identity testing and MFA harness."""
    if not code or not code.isdigit() or len(code) != digits:
        return False
    padded = secret_b32.strip().upper()
    padded += "=" * ((8 - len(padded) % 8) % 8)
    try:
        key = base64.b32decode(padded, casefold=True)
    except Exception:
        return False
    counter = int((time.time() if now is None else now) // step)
    for offset in range(-window, window + 1):
        msg = struct.pack(">Q", counter + offset)
        mac = hmac.new(key, msg, hashlib.sha1).digest()
        pos = mac[-1] & 0x0F
        value = (struct.unpack(">I", mac[pos : pos + 4])[0] & 0x7FFFFFFF) % (10**digits)
        if hmac.compare_digest(f"{value:0{digits}d}", code):
            return True
    return False
