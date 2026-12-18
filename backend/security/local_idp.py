"""Locally reproducible loopback OIDC / JWKS test harness for Phase 5D verification.

Generates ephemeral in-memory RSA/Ed25519 keys ONLY. Never use for real identities.
"""

from __future__ import annotations

import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from uuid import uuid4

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _int_b64(val: int, length: int | None = None) -> str:
    size = length or (val.bit_length() + 7) // 8
    return _b64url(val.to_bytes(size, "big"))


class LocalOIDCHarness:
    """In-process RS256 / Ed25519 key issuer with optional loopback JWKS HTTP server."""

    def __init__(self, issuer: str | None = None, audience: str = "nexus-api") -> None:
        self.audience = audience
        self._server: HTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._keys: dict[str, tuple[str, Any, dict[str, Any]]] = {}
        self.active_kid = ""
        self.issuer = issuer or "http://127.0.0.1:0"
        self.rotate_key("RS256")

    def rotate_key(self, alg: str = "RS256") -> str:
        kid = f"{alg.lower()}-{uuid4().hex[:8]}"
        if alg == "RS256":
            priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            pub = priv.public_key().public_numbers()
            jwk = {
                "kty": "RSA",
                "use": "sig",
                "kid": kid,
                "alg": "RS256",
                "n": _int_b64(pub.n),
                "e": _int_b64(pub.e),
            }
        elif alg == "EdDSA":
            priv = ed25519.Ed25519PrivateKey.generate()
            raw_pub = priv.public_key().public_bytes_raw()
            jwk = {
                "kty": "OKP",
                "crv": "Ed25519",
                "use": "sig",
                "kid": kid,
                "alg": "EdDSA",
                "x": _b64url(raw_pub),
            }
        else:
            raise ValueError(f"Unsupported test key alg: {alg}")
        self._keys[kid] = (alg, priv, jwk)
        self.active_kid = kid
        return kid

    def jwks(self) -> dict[str, Any]:
        return {"keys": [entry[2] for entry in self._keys.values()]}

    def mint(
        self,
        *,
        sub: str = "user-synth-1",
        tenant_id: str = "bank-alpha",
        roles: list[str] | None = None,
        mfa: bool = False,
        ttl: int = 300,
        kid: str | None = None,
        issuer: str | None = None,
        audience: str | None = None,
        jti: str | None = None,
        extra_claims: dict[str, Any] | None = None,
    ) -> str:
        key_id = kid or self.active_kid
        alg, priv, _ = self._keys[key_id]
        now = int(time.time())
        header = {"alg": alg, "typ": "JWT", "kid": key_id}
        claims: dict[str, Any] = {
            "iss": issuer or self.issuer,
            "aud": audience or self.audience,
            "sub": sub,
            "tenant_id": tenant_id,
            "roles": roles if roles is not None else ["analyst"],
            "amr": ["pwd", "otp"] if mfa else ["pwd"],
            "acr": "urn:nexus:aal2" if mfa else "urn:nexus:aal1",
            "jti": jti or uuid4().hex,
            "iat": now,
            "nbf": now,
            "exp": now + ttl,
        }
        if extra_claims:
            claims.update(extra_claims)
        signing_input = (
            f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}."
            f"{_b64url(json.dumps(claims, separators=(',', ':')).encode())}"
        ).encode("ascii")
        if alg == "RS256":
            sig = priv.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
        else:
            sig = priv.sign(signing_input)
        return f"{signing_input.decode('ascii')}.{_b64url(sig)}"

    def start_http(self) -> tuple[str, str]:
        harness = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/.well-known/openid-configuration":
                    body = json.dumps(
                        {
                            "issuer": harness.issuer,
                            "jwks_uri": f"{harness.issuer}/jwks.json",
                            "id_token_signing_alg_values_supported": ["RS256", "EdDSA"],
                        }
                    ).encode()
                elif self.path == "/jwks.json":
                    body = json.dumps(harness.jwks()).encode()
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        port = self._server.server_address[1]
        self.issuer = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.issuer, f"{self.issuer}/jwks.json"

    def stop_http(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
