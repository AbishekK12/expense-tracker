"""Unit tests verifying PostgreSQL repository SQL statements, filters, and SQLSTATE mapping."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from backend.app.exceptions import ConflictError, ValidationDomainError
from backend.app.models import Category, Transaction
from backend.app.repositories import (
    BudgetRepository,
    CategoryRepository,
    TransactionRepository,
)
from backend.app.repositories.common import escape_like, raise_mapped_integrity_error

USER_A = UUID("00000000-0000-4000-8000-000000000101")


class _CaptureSession:
    """Minimal Session stub capturing compiled SQLAlchemy statements."""

    def __init__(self) -> None:
        self.statements: list[tuple[str, dict]] = []
        self.added: list[object] = []

    def execute(self, stmt, params=None):
        compiled = stmt.compile(dialect=postgresql.dialect())
        self.statements.append((str(compiled), dict(compiled.params or {})))
        sql_lower = str(compiled).lower()
        if "count(" in sql_lower:
            return SimpleNamespace(scalar_one=lambda: 0)
        if "insert into public.categories" in sql_lower:
            return SimpleNamespace()
        return SimpleNamespace(
            scalars=lambda: SimpleNamespace(all=lambda: []),
            scalar_one_or_none=lambda: None,
            all=lambda: [],
        )

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def flush(self) -> None:
        pass

    def refresh(self, _obj: object) -> None:
        pass


def test_escape_like_escapes_wildcards() -> None:
    assert escape_like("100%_off\\test") == "100\\%\\_off\\\\test"


def test_integrity_error_sqlstate_mapping() -> None:
    def _make_err(sqlstate: str) -> IntegrityError:
        return IntegrityError("stmt", {}, SimpleNamespace(sqlstate=sqlstate))

    with pytest.raises(ConflictError):
        raise_mapped_integrity_error(_make_err("23505"))

    with pytest.raises(ValidationDomainError, match="Referenced"):
        raise_mapped_integrity_error(_make_err("23503"))

    with pytest.raises(ValidationDomainError, match="constraints"):
        raise_mapped_integrity_error(_make_err("23514"))


def test_transaction_repo_sql_always_filters_user_id_and_deleted_at() -> None:
    session = _CaptureSession()
    repo = TransactionRepository()

    repo.list_transactions(
        session,  # type: ignore[arg-type]
        USER_A,
        transaction_type="expense",
        search="100%_cafe",
        category="Food",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 31),
        min_amount=Decimal("10.00"),
        max_amount=Decimal("500.00"),
        currency="inr",
        sort_by="amount",
        sort_order="asc",
        skip=10,
        limit=25,
    )

    assert len(session.statements) == 2
    for sql, params in session.statements:
        assert "public.transactions.user_id =" in sql
        assert "public.transactions.deleted_at IS NULL" in sql
        assert "public.transactions.transaction_type =" in sql
        assert USER_A in params.values()

    select_sql, select_params = session.statements[1]
    assert "ORDER BY public.transactions.amount ASC, public.transactions.id ASC" in select_sql
    assert "LIMIT" in select_sql and "OFFSET" in select_sql
    assert "100\\%\\_cafe" in "".join(str(v) for v in select_params.values())


def test_category_repo_uses_on_conflict_do_nothing_and_user_filter() -> None:
    session = _CaptureSession()
    repo = CategoryRepository()

    repo.resolve_or_create_active(
        session,  # type: ignore[arg-type]
        USER_A,
        name="Groceries",
        target_kind="expense",
    )

    sqls = [sql for sql, _ in session.statements]
    assert any("ON CONFLICT DO NOTHING" in sql for sql in sqls)
    assert all("user_id" in sql for sql in sqls)


def test_budget_repo_sql_enforces_user_id_and_deleted_at() -> None:
    session = _CaptureSession()
    repo = BudgetRepository()
    repo.list_budgets(
        session,  # type: ignore[arg-type]
        USER_A,
        budget_month=date(2026, 12, 1),
        category="Food",
        currency="INR",
    )

    sql, params = session.statements[0]
    assert "public.budgets.user_id =" in sql
    assert "public.budgets.deleted_at IS NULL" in sql
    assert USER_A in params.values()


def test_orm_models_instantiation_defaults() -> None:
    cat = Category(user_id=USER_A, name="Food", kind="expense", color="#123456", is_archived=False)
    tx = Transaction(
        user_id=USER_A,
        transaction_type="expense",
        description="Synthetic Tea",
        category_name="Food",
        amount=Decimal("50.00"),
        currency="INR",
        transaction_date=date(2026, 12, 1),
    )
    assert cat.name == "Food"
    assert tx.amount == Decimal("50.00")
