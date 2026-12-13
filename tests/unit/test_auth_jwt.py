"""Unit and FastAPI dependency tests for Supabase JWT verification."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

import backend.api.auth as auth_module
from backend.api.auth import AuthenticatedUser, get_auth_settings_dep, verify_supabase_jwt
from backend.api.config import AuthSettings, DatabaseSettings
from backend.api.main import app
from tests.conftest import (
    SYNTHETIC_HS256_SECRET,
    SYNTHETIC_ISSUER,
    SYNTHETIC_JWKS_URL,
    SYNTHETIC_USER_A_EMAIL,
    SYNTHETIC_USER_A_ID,
    build_synthetic_jwt,
)


def _mock_jwks(monkeypatch, public_key) -> None:
    fake_client = MagicMock()
    fake_client.get_signing_key_from_jwt.return_value = SimpleNamespace(key=public_key)
    monkeypatch.setattr(auth_module, "_get_jwk_client", lambda _url: fake_client)


def test_verify_valid_rs256_token(monkeypatch, rsa_keypair, synthetic_auth_settings):
    private_key, public_key = rsa_keypair
    _mock_jwks(monkeypatch, public_key)
    token = build_synthetic_jwt(key=private_key, algorithm="RS256")

    user = verify_supabase_jwt(token, synthetic_auth_settings)
    assert user.id == SYNTHETIC_USER_A_ID
    assert user.email == SYNTHETIC_USER_A_EMAIL
    assert user.role == "authenticated"
    assert user.claims["sub"] == str(SYNTHETIC_USER_A_ID)


def test_verify_valid_es256_token(monkeypatch, ec_keypair, synthetic_auth_settings):
    private_key, public_key = ec_keypair
    _mock_jwks(monkeypatch, public_key)
    token = build_synthetic_jwt(key=private_key, algorithm="ES256")

    user = verify_supabase_jwt(token, synthetic_auth_settings)
    assert user.id == SYNTHETIC_USER_A_ID
    assert user.role == "authenticated"


def test_verify_valid_hs256_token_when_secret_configured():
    settings = AuthSettings(
        jwks_url=None,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
        jwt_secret=SYNTHETIC_HS256_SECRET,
    )
    token = build_synthetic_jwt(key=SYNTHETIC_HS256_SECRET, algorithm="HS256")
    user = verify_supabase_jwt(token, settings)
    assert user.id == SYNTHETIC_USER_A_ID


def test_reject_hs256_when_only_jwks_configured(monkeypatch, rsa_keypair, synthetic_auth_settings):
    _, public_key = rsa_keypair
    _mock_jwks(monkeypatch, public_key)
    token = build_synthetic_jwt(key=SYNTHETIC_HS256_SECRET, algorithm="HS256")

    with pytest.raises(HTTPException) as exc:
        verify_supabase_jwt(token, synthetic_auth_settings)
    assert exc.value.status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp_delta_seconds": -120},
        {"aud": "anon"},
        {"iss": "https://evil.example/auth/v1"},
        {"role": "service_role"},
        {"role": "anon"},
        {"role": None},
        {"sub": "not-a-valid-uuid"},
        {"sub": None},
    ],
)
def test_reject_invalid_claims(monkeypatch, rsa_keypair, synthetic_auth_settings, overrides):
    private_key, public_key = rsa_keypair
    _mock_jwks(monkeypatch, public_key)
    token = build_synthetic_jwt(key=private_key, algorithm="RS256", **overrides)

    with pytest.raises(HTTPException) as exc:
        verify_supabase_jwt(token, synthetic_auth_settings)
    assert exc.value.status_code == 401


def test_reject_tampered_signature_and_alg_none(monkeypatch, rsa_keypair, synthetic_auth_settings):
    private_key, public_key = rsa_keypair
    _mock_jwks(monkeypatch, public_key)
    token = build_synthetic_jwt(key=private_key, algorithm="RS256")
    tampered = token[:-4] + "AAAA"
    with pytest.raises(HTTPException) as exc:
        verify_supabase_jwt(tampered, synthetic_auth_settings)
    assert exc.value.status_code == 401

    none_token = build_synthetic_jwt(key="", algorithm="none")
    with pytest.raises(HTTPException) as exc_none:
        verify_supabase_jwt(none_token, synthetic_auth_settings)
    assert exc_none.value.status_code == 401


def test_unconfigured_auth_provider_returns_503():
    settings = AuthSettings(jwks_url=None, jwt_secret=None)
    token = build_synthetic_jwt(key=SYNTHETIC_HS256_SECRET, algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        verify_supabase_jwt(token, settings)
    assert exc.value.status_code == 503


def test_auth_me_endpoint_rejects_missing_and_malformed_headers():
    app.dependency_overrides[get_auth_settings_dep] = lambda: AuthSettings(
        jwks_url=SYNTHETIC_JWKS_URL,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
    )
    try:
        client = TestClient(app)
        resp_missing = client.get("/api/auth/me")
        assert resp_missing.status_code == 401
        assert resp_missing.headers.get("www-authenticate") == "Bearer"

        resp_basic = client.get("/api/auth/me", headers={"Authorization": "Basic abc123"})
        assert resp_basic.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_auth_me_endpoint_binds_rls_context_in_transaction(monkeypatch):
    settings = AuthSettings(
        jwks_url=None,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
        jwt_secret=SYNTHETIC_HS256_SECRET,
    )
    token = build_synthetic_jwt(key=SYNTHETIC_HS256_SECRET, algorithm="HS256")

    executed_calls: list[tuple[str, dict]] = []

    class _FakeBegin:
        def __enter__(self):
            fake_session._in_tx = True
            return self

        def __exit__(self, exc_type, exc, tb):
            fake_session._in_tx = False
            return False

    class _FakeSession:
        def __init__(self):
            self._in_tx = False
            self.closed = False

        def in_transaction(self) -> bool:
            return self._in_tx

        def begin(self):
            return _FakeBegin()

        def execute(self, stmt, params=None):
            sql = str(stmt)
            executed_calls.append((sql, params or {}))
            if "auth.uid()" in sql:
                return SimpleNamespace(scalar_one_or_none=lambda: SYNTHETIC_USER_A_ID)
            return SimpleNamespace()

        def get(self, _model, _pk):
            return None

        def close(self):
            self.closed = True

    fake_session = _FakeSession()
    app.state.session_factory = lambda: fake_session
    app.dependency_overrides[get_auth_settings_dep] = lambda: settings
    try:
        client = TestClient(app)
        resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["user_id"] == str(SYNTHETIC_USER_A_ID)
        assert body["db_auth_uid"] == str(SYNTHETIC_USER_A_ID)
        assert body["profile_exists"] is False
        assert fake_session.closed is True

        rls_sql, rls_params = executed_calls[0]
        assert "set_config('role', 'authenticated', true)" in rls_sql
        assert rls_params["sub"] == str(SYNTHETIC_USER_A_ID)
    finally:
        app.dependency_overrides.clear()
        app.state.session_factory = None


def test_get_db_session_rolls_back_and_closes_on_route_error():
    settings = AuthSettings(
        jwks_url=None,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
        jwt_secret=SYNTHETIC_HS256_SECRET,
    )
    token = build_synthetic_jwt(key=SYNTHETIC_HS256_SECRET, algorithm="HS256")
    tx_exit_args: list[tuple] = []

    class _FakeBegin:
        def __enter__(self):
            fake_session._in_tx = True
            return self

        def __exit__(self, exc_type, exc, tb):
            tx_exit_args.append((exc_type, exc))
            fake_session._in_tx = False
            return False

    class _FailingSession:
        def __init__(self):
            self._in_tx = False
            self.closed = False

        def in_transaction(self) -> bool:
            return self._in_tx

        def begin(self):
            return _FakeBegin()

        def execute(self, stmt, params=None):
            if "auth.uid()" in str(stmt):
                raise RuntimeError("simulated query failure")
            return SimpleNamespace()

        def close(self):
            self.closed = True

    fake_session = _FailingSession()
    app.state.session_factory = lambda: fake_session
    app.dependency_overrides[get_auth_settings_dep] = lambda: settings
    try:
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 500
        assert fake_session.closed is True
        assert len(tx_exit_args) == 1
        assert tx_exit_args[0][0] is RuntimeError
    finally:
        app.dependency_overrides.clear()
        app.state.session_factory = None


def test_settings_repr_never_exposes_secrets():
    db_cfg = DatabaseSettings(database_url="postgresql+psycopg://app_user:supersecret@localhost:5432/postgres")
    auth_cfg = AuthSettings(jwt_secret="supersecret-jwt-key")
    assert "supersecret" not in repr(db_cfg)
    assert "supersecret-jwt-key" not in repr(auth_cfg)
