"""Production-oriented security adapters for NEXUS."""

from .identity import (
    MFA_AMR_VALUES,
    PRIVILEGED_PERMISSIONS,
    ROLE_PERMISSIONS,
    AuthError,
    IdentityPrincipal,
    JWKSVerifier,
    OIDCConfig,
    authorize,
    verify_totp,
)

__all__ = [
    "AuthError",
    "IdentityPrincipal",
    "JWKSVerifier",
    "MFA_AMR_VALUES",
    "OIDCConfig",
    "PRIVILEGED_PERMISSIONS",
    "ROLE_PERMISSIONS",
    "authorize",
    "verify_totp",
]
