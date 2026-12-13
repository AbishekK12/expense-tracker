"""Live PostgreSQL integration tests for restricted app_user, RLS isolation, and pool reuse.

Execution note:
- Requires `DATABASE_URL` configured with the restricted `app_user` role (never `postgres`/`service_role`).
- Optional `TEST_ADMIN_DATABASE_URL` may be supplied in local/CI integration runs solely to seed
  and clean up synthetic `auth.users` rows (`00000000-0000-4000-8000-000000000101` / `...102`).
"""

from datetime import date
from decimal import Decimal
import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from backend.app.auth import get_auth_settings_dep
from backend.app.config import AuthSettings, DatabaseSettings, get_database_url
from backend.app.database import (
    _normalize_database_url,
    create_db_engine,
    create_runtime_db_engine,
    create_session_factory,
)
from backend.app.main import app
from backend.app.models import Category, Profile, Transaction
from tests.conftest import (
    SYNTHETIC_HS256_SECRET,
    SYNTHETIC_ISSUER,
    SYNTHETIC_USER_A_EMAIL,
    SYNTHETIC_USER_A_ID,
    SYNTHETIC_USER_B_EMAIL,
    SYNTHETIC_USER_B_ID,
    build_synthetic_jwt,
)


def _require_app_user_url() -> str:
    raw = get_database_url()
    if not raw:
        pytest.skip("DATABASE_URL is not configured.")
    url = _normalize_database_url(raw)
    base_role = (url.username or "").split(".", 1)[0].lower()
    if base_role in {"postgres", "service_role", "supabase_admin"}:
        pytest.skip("DATABASE_URL still uses a privileged role; switch to app_user to run RLS integration tests.")
    return raw


@pytest.fixture(scope="module")
def app_user_engine():
    app_url = _require_app_user_url()
    settings = DatabaseSettings(database_url=app_url, pool_mode="session", pool_size=1, max_overflow=0)
    engine = create_runtime_db_engine(settings)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def seeded_synthetic_users(app_user_engine):
    admin_url = os.getenv("TEST_ADMIN_DATABASE_URL", "").strip()
    if not admin_url:
        pytest.skip("TEST_ADMIN_DATABASE_URL not set; skipping live multi-user seed setup.")

    admin_engine = create_db_engine(admin_url, allow_privileged=True)
    with admin_engine.begin() as conn:
        for uid, email in (
            (SYNTHETIC_USER_A_ID, SYNTHETIC_USER_A_EMAIL),
            (SYNTHETIC_USER_B_ID, SYNTHETIC_USER_B_EMAIL),
        ):
            conn.execute(
                text(
                    """
                    INSERT INTO auth.users (
                        id, instance_id, aud, role, email, encrypted_password,
                        email_confirmed_at, raw_app_meta_data, raw_user_meta_data,
                        created_at, updated_at, is_sso_user
                    )
                    VALUES (
                        :id, '00000000-0000-0000-0000-000000000000'::uuid,
                        'authenticated', 'authenticated', :email, '',
                        now(), '{"provider":"email","providers":["email"]}'::jsonb,
                        '{}'::jsonb, now(), now(), FALSE
                    )
                    ON CONFLICT (id) DO NOTHING
                    """
                ),
                {"id": uid, "email": email},
            )
    try:
        yield
    finally:
        with admin_engine.begin() as conn:
            conn.execute(
                text("DELETE FROM auth.users WHERE id IN (:a, :b)"),
                {"a": SYNTHETIC_USER_A_ID, "b": SYNTHETIC_USER_B_ID},
            )
        admin_engine.dispose()


def test_app_user_cannot_bypass_rls_or_escalate(app_user_engine):
    with app_user_engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT rolsuper, rolinherit, rolbypassrls
                FROM pg_roles
                WHERE rolname = 'app_user'
                """
            )
        ).one()
        assert row.rolsuper is False
        assert row.rolinherit is False
        assert row.rolbypassrls is False

        with pytest.raises(ProgrammingError):
            conn.execute(text("SELECT count(*) FROM public.transactions"))
        conn.rollback()

        with pytest.raises(ProgrammingError):
            conn.execute(text("SET ROLE postgres"))
        conn.rollback()

        with pytest.raises(ProgrammingError):
            conn.execute(text("SET ROLE service_role"))
        conn.rollback()


def test_live_pool_reuse_auth_uid_and_currencies_without_admin(app_user_engine):
    """Verify live pool_size=1 connection reuse, JWT auth, and RLS role reset without admin seed."""
    app.state.db_engine = app_user_engine
    app.state.session_factory = create_session_factory(app_user_engine)
    app.dependency_overrides[get_auth_settings_dep] = lambda: AuthSettings(
        jwks_url=None,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
        jwt_secret=SYNTHETIC_HS256_SECRET,
    )

    token_a = build_synthetic_jwt(
        key=SYNTHETIC_HS256_SECRET,
        algorithm="HS256",
        sub=str(SYNTHETIC_USER_A_ID),
        email=SYNTHETIC_USER_A_EMAIL,
    )
    token_b = build_synthetic_jwt(
        key=SYNTHETIC_HS256_SECRET,
        algorithm="HS256",
        sub=str(SYNTHETIC_USER_B_ID),
        email=SYNTHETIC_USER_B_EMAIL,
    )

    try:
        client = TestClient(app)

        resp_a = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_a}"})
        assert resp_a.status_code == 200
        assert resp_a.json()["db_auth_uid"] == str(SYNTHETIC_USER_A_ID)

        resp_b = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_b}"})
        assert resp_b.status_code == 200
        assert resp_b.json()["db_auth_uid"] == str(SYNTHETIC_USER_B_ID)

        curr_resp = client.get("/api/currencies", headers={"Authorization": f"Bearer {token_a}"})
        assert curr_resp.status_code == 200
        assert curr_resp.json()["total"] >= 150

        # Confirm rollback leaves pooled connection reset to app_user with no leaked sub
        factory = app.state.session_factory
        with pytest.raises(IntegrityError):
            with factory() as s_err:
                with s_err.begin():
                    s_err.execute(
                        text(
                            """
                            SELECT set_config('role', 'authenticated', true),
                                   set_config('request.jwt.claim.sub', :sub, true),
                                   set_config('request.jwt.claim.role', 'authenticated', true)
                            """
                        ),
                        {"sub": str(SYNTHETIC_USER_A_ID)},
                    )
                    s_err.add(
                        Transaction(
                            user_id=SYNTHETIC_USER_A_ID,
                            transaction_type="expense",
                            description="Invalid Currency",
                            category_name="Misc",
                            amount=Decimal("10.00"),
                            currency="XXX",
                            transaction_date=date(2026, 12, 13),
                        )
                    )

        with factory() as s_after:
            with s_after.begin():
                assert s_after.execute(text("SELECT current_user")).scalar_one() == "app_user"
                assert (
                    s_after.execute(
                        text("SELECT nullif(current_setting('request.jwt.claim.sub', true), '')")
                    ).scalar_one_or_none()
                    is None
                )
    finally:
        app.dependency_overrides.clear()
        app.state.session_factory = None
        app.state.db_engine = None


def test_pooled_connection_reuse_and_user_isolation(app_user_engine, seeded_synthetic_users):
    app.state.db_engine = app_user_engine
    app.state.session_factory = create_session_factory(app_user_engine)
    app.dependency_overrides[get_auth_settings_dep] = lambda: AuthSettings(
        jwks_url=None,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
        jwt_secret=SYNTHETIC_HS256_SECRET,
    )

    token_a = build_synthetic_jwt(
        key=SYNTHETIC_HS256_SECRET,
        algorithm="HS256",
        sub=str(SYNTHETIC_USER_A_ID),
        email=SYNTHETIC_USER_A_EMAIL,
    )
    token_b = build_synthetic_jwt(
        key=SYNTHETIC_HS256_SECRET,
        algorithm="HS256",
        sub=str(SYNTHETIC_USER_B_ID),
        email=SYNTHETIC_USER_B_EMAIL,
    )

    try:
        client = TestClient(app)

        # Request 1: User A
        resp_a = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_a}"})
        assert resp_a.status_code == 200
        assert resp_a.json()["db_auth_uid"] == str(SYNTHETIC_USER_A_ID)

        # Request 2 (same pooled connection): User B
        resp_b = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_b}"})
        assert resp_b.status_code == 200
        assert resp_b.json()["db_auth_uid"] == str(SYNTHETIC_USER_B_ID)

        # Request 3: Missing JWT rejected
        assert client.get("/api/auth/me").status_code == 401

        # Verify session_user / current_user and cross-user isolation directly via session_factory
        factory = app.state.session_factory
        cat_a_id = uuid4()
        tx_a_id = uuid4()

        with factory() as s_a:
            with s_a.begin():
                s_a.execute(
                    text(
                        """
                        SELECT set_config('role', 'authenticated', true),
                               set_config('request.jwt.claim.sub', :sub, true),
                               set_config('request.jwt.claim.role', 'authenticated', true)
                        """
                    ),
                    {"sub": str(SYNTHETIC_USER_A_ID)},
                )
                roles = s_a.execute(text("SELECT session_user, current_user")).one()
                assert roles.session_user == "app_user"
                assert roles.current_user == "authenticated"

                s_a.add(
                    Category(
                        id=cat_a_id,
                        user_id=SYNTHETIC_USER_A_ID,
                        name=f"SynthCat-{cat_a_id.hex[:6]}",
                        kind="expense",
                    )
                )
                s_a.add(
                    Transaction(
                        id=tx_a_id,
                        user_id=SYNTHETIC_USER_A_ID,
                        category_id=cat_a_id,
                        transaction_type="expense",
                        description="Synthetic Coffee",
                        category_name="Food",
                        amount=Decimal("125.50"),
                        currency="INR",
                        transaction_date=date(2026, 12, 13),
                    )
                )

        # Same pooled connection reused as User B must see 0 of User A's rows and no stale claims
        with factory() as s_b:
            with s_b.begin():
                pre_role = s_b.execute(text("SELECT current_user")).scalar_one()
                pre_sub = s_b.execute(
                    text("SELECT nullif(current_setting('request.jwt.claim.sub', true), '')")
                ).scalar_one_or_none()
                assert pre_role == "app_user"
                assert pre_sub is None
                s_b.execute(
                    text(
                        """
                        SELECT set_config('role', 'authenticated', true),
                               set_config('request.jwt.claim.sub', :sub, true),
                               set_config('request.jwt.claim.role', 'authenticated', true)
                        """
                    ),
                    {"sub": str(SYNTHETIC_USER_B_ID)},
                )
                assert s_b.execute(text("SELECT auth.uid()")).scalar_one() == SYNTHETIC_USER_B_ID
                assert s_b.execute(select(Transaction).where(Transaction.id == tx_a_id)).scalar_one_or_none() is None
                assert s_b.execute(select(Profile).where(Profile.id == SYNTHETIC_USER_A_ID)).scalar_one_or_none() is None

        # Rollback check on constraint error leaves pooled connection clean
        with pytest.raises(IntegrityError):
            with factory() as s_err:
                with s_err.begin():
                    s_err.execute(
                        text(
                            """
                            SELECT set_config('role', 'authenticated', true),
                                   set_config('request.jwt.claim.sub', :sub, true),
                                   set_config('request.jwt.claim.role', 'authenticated', true)
                            """
                        ),
                        {"sub": str(SYNTHETIC_USER_B_ID)},
                    )
                    s_err.add(
                        Transaction(
                            user_id=SYNTHETIC_USER_B_ID,
                            transaction_type="expense",
                            description="Invalid Currency",
                            category_name="Misc",
                            amount=Decimal("10.00"),
                            currency="XXX",
                            transaction_date=date(2026, 12, 13),
                        )
                    )

        with factory() as s_after:
            with s_after.begin():
                assert s_after.execute(text("SELECT current_user")).scalar_one() == "app_user"
                assert (
                    s_after.execute(
                        text("SELECT nullif(current_setting('request.jwt.claim.sub', true), '')")
                    ).scalar_one_or_none()
                    is None
                )
    finally:
        app.dependency_overrides.clear()
        app.state.session_factory = None
        app.state.db_engine = None
