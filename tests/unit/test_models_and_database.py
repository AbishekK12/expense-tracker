"""Unit tests for SQLAlchemy ORM models, pooler selection, and role guards."""

from decimal import Decimal

import pytest
from sqlalchemy import Numeric
from sqlalchemy.pool import NullPool, QueuePool

from backend.api.config import DatabaseSettings
from backend.api.database import (
    _normalize_database_url,
    _redact_secrets,
    create_db_engine,
    create_runtime_db_engine,
)
from backend.api.models import Base, Budget, Category, Currency, Profile, Transaction


def test_orm_metadata_contains_expected_tables_and_decimal_columns():
    expected_tables = {
        "public.currencies",
        "public.profiles",
        "public.categories",
        "public.transactions",
        "public.budgets",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    for model in (Transaction, Budget):
        amount_col = model.__table__.c.amount
        assert isinstance(amount_col.type, Numeric)
        assert amount_col.type.precision == 18
        assert amount_col.type.scale == 4
        assert amount_col.type.python_type is Decimal

    tx_fk_names = {fk.name for fk in Transaction.__table__.foreign_key_constraints}
    budget_fk_names = {fk.name for fk in Budget.__table__.foreign_key_constraints}
    assert "fk_transactions_category_owner" in tx_fk_names
    assert "fk_budgets_category_owner" in budget_fk_names
    assert Currency.__table__.c.code.primary_key is True
    assert Profile.__table__.c.id.primary_key is True
    assert Category.__table__.c.id.primary_key is True


def test_normalize_database_url_and_secret_redaction():
    url = _normalize_database_url(
        "postgresql://app_user.proj:secret123@aws-1-ap-northeast-2.pooler.supabase.com:5432/postgres"
    )
    assert url.drivername == "postgresql+psycopg"
    assert url.username == "app_user.proj"

    redacted = _redact_secrets(
        "failed connecting postgresql+psycopg://app_user:secret123@host:5432/postgres"
    )
    assert "secret123" not in redacted
    assert "app_user:***@" in redacted

    with pytest.raises(ValueError, match="Unsupported database driver"):
        _normalize_database_url("sqlite:///./local.db")


@pytest.mark.parametrize(
    "username",
    [
        "postgres",
        "postgres.jiqireolvhowccpcnmnk",
        "service_role",
        "service_role.jiqireolvhowccpcnmnk",
        "supabase_admin",
    ],
)
def test_runtime_engine_rejects_privileged_roles(username):
    dsn = f"postgresql+psycopg://{username}:placeholder@aws-1-ap-northeast-2.pooler.supabase.com:5432/postgres"
    settings = DatabaseSettings(database_url=dsn)
    with pytest.raises(ValueError, match="must not use privileged role"):
        create_runtime_db_engine(settings)


def test_pool_mode_selection_for_session_and_transaction_poolers():
    session_dsn = "postgresql+psycopg://app_user.proj:placeholder@aws-1-ap-northeast-2.pooler.supabase.com:5432/postgres"
    session_engine = create_db_engine(
        session_dsn,
        settings=DatabaseSettings(database_url=session_dsn, pool_mode="auto", pool_size=3, max_overflow=2),
    )
    try:
        assert isinstance(session_engine.pool, QueuePool)
        assert session_engine.pool.size() == 3
    finally:
        session_engine.dispose()

    tx_dsn = "postgresql+psycopg://app_user.proj:placeholder@aws-1-ap-northeast-2.pooler.supabase.com:6543/postgres"
    tx_engine = create_db_engine(
        tx_dsn,
        settings=DatabaseSettings(database_url=tx_dsn, pool_mode="auto"),
    )
    try:
        assert isinstance(tx_engine.pool, NullPool)
    finally:
        tx_engine.dispose()
