"""Independent PostgreSQL connection smoke test (SELECT 1) and runtime role checks."""

import pytest

from backend.app.config import DatabaseSettings, get_database_url
from backend.app.database import create_runtime_db_engine, verify_database_connection


def test_postgresql_session_pooler_select_one() -> None:
    """Verify PostgreSQL connectivity via DATABASE_URL in backend/.env."""
    if not get_database_url():
        pytest.skip("DATABASE_URL is not configured in backend/.env or environment.")

    assert verify_database_connection() == 1


def test_runtime_engine_never_allows_postgres_or_service_role() -> None:
    """Confirm the runtime database engine rejects privileged roles."""
    for role in ("postgres", "postgres.projectref", "service_role"):
        settings = DatabaseSettings(
            database_url=f"postgresql+psycopg://{role}:placeholder@localhost:5432/postgres"
        )
        with pytest.raises(ValueError, match="must not use privileged role"):
            create_runtime_db_engine(settings)
