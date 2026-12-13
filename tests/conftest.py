"""Shared synthetic test fixtures for PaisaFlow unit and integration tests."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric import ec, rsa
import jwt
import pytest

from backend.app.config import AuthSettings

SYNTHETIC_USER_A_ID = UUID("00000000-0000-4000-8000-000000000101")
SYNTHETIC_USER_B_ID = UUID("00000000-0000-4000-8000-000000000102")
SYNTHETIC_USER_A_EMAIL = "synthetic.user.a@paisaflow.example"
SYNTHETIC_USER_B_EMAIL = "synthetic.user.b@paisaflow.example"
SYNTHETIC_HS256_SECRET = "synthetic-test-only-hs256-secret-key-32bytes"
SYNTHETIC_ISSUER = "https://synthetic.supabase.example/auth/v1"
SYNTHETIC_JWKS_URL = "https://synthetic.supabase.example/auth/v1/.well-known/jwks.json"


@pytest.fixture(scope="session")
def rsa_keypair():
    """Generate an in-memory RSA keypair for synthetic RS256 JWT tests."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


@pytest.fixture(scope="session")
def ec_keypair():
    """Generate an in-memory P-256 EC keypair for synthetic ES256 JWT tests."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    return private_key, private_key.public_key()


@pytest.fixture
def synthetic_auth_settings() -> AuthSettings:
    """Return AuthSettings wired to synthetic issuer and JWKS URL."""
    return AuthSettings(
        supabase_url="https://synthetic.supabase.example",
        jwks_url=SYNTHETIC_JWKS_URL,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
        jwt_secret=None,
        jwt_leeway_seconds=10,
    )


def build_synthetic_jwt(
    *,
    key: Any,
    algorithm: str = "RS256",
    sub: str | None = str(SYNTHETIC_USER_A_ID),
    email: str | None = SYNTHETIC_USER_A_EMAIL,
    role: str | None = "authenticated",
    aud: str | None = "authenticated",
    iss: str | None = SYNTHETIC_ISSUER,
    exp_delta_seconds: int = 3600,
    kid: str = "synthetic-key-1",
) -> str:
    """Create a synthetic JWT for testing (never uses real user credentials)."""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_delta_seconds)).timestamp()),
    }
    if sub is not None:
        payload["sub"] = sub
    if email is not None:
        payload["email"] = email
    if role is not None:
        payload["role"] = role
    if aud is not None:
        payload["aud"] = aud
    if iss is not None:
        payload["iss"] = iss

    return jwt.encode(payload, key, algorithm=algorithm, headers={"kid": kid})
