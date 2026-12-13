"""Supabase Auth JWT verification and FastAPI authentication dependencies."""

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import InvalidTokenError, PyJWKClient, PyJWKClientError

from backend.app.config import AuthSettings, get_auth_settings

_ASYMMETRIC_ALGORITHMS = frozenset({"ES256", "RS256", "EdDSA"})
_SYMMETRIC_ALGORITHMS = frozenset({"HS256"})
_BEARER_SCHEME = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified user identity extracted exclusively from a validated Supabase JWT."""

    id: UUID
    email: str | None = None
    role: str = "authenticated"
    claims: dict[str, Any] = field(default_factory=dict)


@lru_cache(maxsize=8)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    """Return a cached JWKS client for asymmetric Supabase token verification."""
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=300, timeout=10)


def _unauthorized(detail: str = "Invalid or expired authentication token.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def verify_supabase_jwt(token: str, settings: AuthSettings) -> AuthenticatedUser:
    """Validate signature, expiration, audience, issuer, role, and UUID subject of a JWT."""
    if not token or not token.strip():
        raise _unauthorized("Missing authentication token.")

    if not settings.jwks_url and not settings.jwt_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication provider is not configured.",
        )

    try:
        header = jwt.get_unverified_header(token)
    except InvalidTokenError as exc:
        raise _unauthorized() from exc

    algorithm = str(header.get("alg", "")).strip()
    if not algorithm or algorithm.lower() == "none":
        raise _unauthorized()

    required_claims = ["exp", "sub", "aud"]
    if settings.jwt_issuer:
        required_claims.append("iss")

    decode_kwargs: dict[str, Any] = {
        "audience": settings.jwt_audience,
        "leeway": settings.jwt_leeway_seconds,
        "options": {"require": required_claims},
    }
    if settings.jwt_issuer:
        decode_kwargs["issuer"] = settings.jwt_issuer

    try:
        if algorithm in _ASYMMETRIC_ALGORITHMS:
            if not settings.jwks_url:
                raise _unauthorized()
            signing_key = _get_jwk_client(settings.jwks_url).get_signing_key_from_jwt(token).key
            payload = jwt.decode(
                token,
                signing_key,
                algorithms=[algorithm],
                **decode_kwargs,
            )
        elif algorithm in _SYMMETRIC_ALGORITHMS:
            if not settings.jwt_secret:
                raise _unauthorized()
            payload = jwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[algorithm],
                **decode_kwargs,
            )
        else:
            raise _unauthorized()
    except (InvalidTokenError, PyJWKClientError) as exc:
        raise _unauthorized() from exc

    role = payload.get("role")
    if role != "authenticated":
        raise _unauthorized()

    raw_sub = payload.get("sub")
    try:
        user_id = UUID(str(raw_sub))
    except (TypeError, ValueError, AttributeError) as exc:
        raise _unauthorized() from exc

    raw_email = payload.get("email")
    email = str(raw_email).strip() if isinstance(raw_email, str) and raw_email.strip() else None

    safe_claims: dict[str, Any] = {
        "sub": str(user_id),
        "role": "authenticated",
        "aud": settings.jwt_audience,
    }
    if email is not None:
        safe_claims["email"] = email

    return AuthenticatedUser(
        id=user_id,
        email=email,
        role="authenticated",
        claims=safe_claims,
    )


def get_auth_settings_dep() -> AuthSettings:
    """FastAPI dependency provider for AuthSettings (supports test overrides)."""
    return get_auth_settings()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_BEARER_SCHEME),
    settings: AuthSettings = Depends(get_auth_settings_dep),
) -> AuthenticatedUser:
    """Authenticate an incoming Bearer JWT and return the verified user identity."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Missing or invalid Bearer token.")
    return verify_supabase_jwt(credentials.credentials, settings)
