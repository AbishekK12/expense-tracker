"""Repository for user-owned monthly budgets."""

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.budget import Budget
from backend.app.models.transaction import Transaction
from backend.app.repositories.common import raise_mapped_integrity_error


def _next_month_start(month_start: date) -> date:
    if month_start.month == 12:
        return date(month_start.year + 1, 1, 1)
    return date(month_start.year, month_start.month + 1, 1)


class BudgetRepository:
    """Data access for public.budgets with explicit user_id and soft-delete filters."""

    def list_budgets(
        self,
        session: Session,
        user_id: UUID,
        *,
        budget_month: date | None = None,
        category: str | None = None,
        currency: str | None = None,
    ) -> list[Budget]:
        conditions = [
            Budget.user_id == user_id,
            Budget.deleted_at.is_(None),
        ]
        if budget_month is not None:
            conditions.append(Budget.budget_month == budget_month)
        if category and category.strip():
            conditions.append(
                func.lower(func.btrim(Budget.category_name)) == category.strip().lower()
            )
        if currency and currency.strip():
            conditions.append(Budget.currency == currency.strip().upper())

        stmt = (
            select(Budget)
            .where(*conditions)
            .order_by(
                Budget.budget_month.desc(),
                func.lower(Budget.category_name).asc(),
                Budget.id.asc(),
            )
        )
        return list(session.execute(stmt).scalars().all())

    def get_by_id(
        self,
        session: Session,
        user_id: UUID,
        budget_id: UUID,
    ) -> Budget | None:
        stmt = select(Budget).where(
            Budget.id == budget_id,
            Budget.user_id == user_id,
            Budget.deleted_at.is_(None),
        )
        return session.execute(stmt).scalar_one_or_none()

    def create(
        self,
        session: Session,
        user_id: UUID,
        *,
        category_id: UUID | None,
        category_name: str,
        budget_month: date,
        amount: Decimal,
        currency: str,
    ) -> Budget:
        budget = Budget(
            user_id=user_id,
            category_id=category_id,
            category_name=category_name.strip(),
            budget_month=budget_month,
            amount=amount,
            currency=currency.upper(),
        )
        session.add(budget)
        try:
            session.flush()
        except IntegrityError as exc:
            raise_mapped_integrity_error(
                exc,
                conflict_message="A budget already exists for this category and month.",
                fk_message="Referenced category or currency is invalid.",
                check_message="Budget month, amount, currency, or category violates database constraints.",
            )
        session.refresh(budget)
        return budget

    def update(
        self,
        session: Session,
        budget: Budget,
        *,
        category_id: UUID | None,
        category_name: str,
        budget_month: date,
        amount: Decimal,
        currency: str,
    ) -> Budget:
        budget.category_id = category_id
        budget.category_name = category_name.strip()
        budget.budget_month = budget_month
        budget.amount = amount
        budget.currency = currency.upper()
        try:
            session.flush()
        except IntegrityError as exc:
            raise_mapped_integrity_error(
                exc,
                conflict_message="A budget already exists for this category and month.",
                fk_message="Referenced category or currency is invalid.",
                check_message="Budget month, amount, currency, or category violates database constraints.",
            )
        session.refresh(budget)
        return budget

    def soft_delete(self, session: Session, budget: Budget) -> None:
        budget.deleted_at = datetime.now(timezone.utc)
        session.flush()

    def compute_spent_for_budgets(
        self,
        session: Session,
        user_id: UUID,
        budgets: list[Budget],
    ) -> dict[UUID, Decimal]:
        """Compute exact Decimal spending per budget in a single grouped SQL query."""
        if not budgets:
            return {}

        min_month = min(b.budget_month for b in budgets)
        max_month_end = _next_month_start(max(b.budget_month for b in budgets))
        currencies = sorted({b.currency.strip().upper() for b in budgets})

        year_expr = cast(func.extract("year", Transaction.transaction_date), Integer)
        month_expr = cast(func.extract("month", Transaction.transaction_date), Integer)
        norm_name_expr = func.lower(func.btrim(Transaction.category_name))

        stmt = (
            select(
                Transaction.category_id,
                norm_name_expr.label("norm_name"),
                Transaction.currency,
                year_expr.label("yr"),
                month_expr.label("mo"),
                func.coalesce(func.sum(Transaction.amount), 0).label("spent"),
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.transaction_type == "expense",
                Transaction.deleted_at.is_(None),
                Transaction.currency.in_(currencies),
                Transaction.transaction_date >= min_month,
                Transaction.transaction_date < max_month_end,
            )
            .group_by(
                Transaction.category_id,
                norm_name_expr,
                Transaction.currency,
                year_expr,
                month_expr,
            )
        )

        by_cat_id: dict[tuple[UUID, str, int, int], Decimal] = {}
        by_unlinked_name: dict[tuple[str, str, int, int], Decimal] = {}
        for cat_id, norm_name, curr, yr, mo, spent in session.execute(stmt).all():
            curr_code = str(curr).strip().upper()
            spent_dec = Decimal(spent)
            if cat_id is not None:
                key = (cat_id, curr_code, int(yr), int(mo))
                by_cat_id[key] = by_cat_id.get(key, Decimal("0")) + spent_dec
            else:
                key_name = (str(norm_name), curr_code, int(yr), int(mo))
                by_unlinked_name[key_name] = by_unlinked_name.get(key_name, Decimal("0")) + spent_dec

        result: dict[UUID, Decimal] = {}
        for budget in budgets:
            curr_code = budget.currency.strip().upper()
            yr = budget.budget_month.year
            mo = budget.budget_month.month
            if budget.category_id is not None:
                result[budget.id] = by_cat_id.get(
                    (budget.category_id, curr_code, yr, mo),
                    Decimal("0"),
                )
            else:
                result[budget.id] = by_unlinked_name.get(
                    (budget.category_name.strip().lower(), curr_code, yr, mo),
                    Decimal("0"),
                )
        return result
