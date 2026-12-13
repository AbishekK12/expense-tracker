"""Repository for unified public.transactions ledger (expenses and income)."""

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Integer, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.transaction import Transaction
from backend.app.repositories.common import escape_like, raise_mapped_integrity_error


class TransactionRepository:
    """Data access for public.transactions with explicit user_id and soft-delete filters."""

    def _base_conditions(
        self,
        user_id: UUID,
        *,
        transaction_type: str | None = None,
        search: str | None = None,
        category: str | None = None,
        category_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        currency: str | None = None,
    ) -> list:
        conditions = [
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        ]
        if transaction_type is not None:
            conditions.append(Transaction.transaction_type == transaction_type)
        if search and search.strip():
            pattern = f"%{escape_like(search.strip())}%"
            conditions.append(
                or_(
                    Transaction.description.ilike(pattern, escape="\\"),
                    Transaction.category_name.ilike(pattern, escape="\\"),
                )
            )
        if category and category.strip():
            conditions.append(
                func.lower(func.btrim(Transaction.category_name)) == category.strip().lower()
            )
        if category_id is not None:
            conditions.append(Transaction.category_id == category_id)
        if start_date is not None:
            conditions.append(Transaction.transaction_date >= start_date)
        if end_date is not None:
            conditions.append(Transaction.transaction_date <= end_date)
        if min_amount is not None:
            conditions.append(Transaction.amount >= min_amount)
        if max_amount is not None:
            conditions.append(Transaction.amount <= max_amount)
        if currency and currency.strip():
            conditions.append(Transaction.currency == currency.strip().upper())
        return conditions

    def list_transactions(
        self,
        session: Session,
        user_id: UUID,
        *,
        transaction_type: str,
        search: str | None = None,
        category: str | None = None,
        category_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        currency: str | None = None,
        sort_by: str = "date",
        sort_order: str = "desc",
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[Transaction], int]:
        conditions = self._base_conditions(
            user_id,
            transaction_type=transaction_type,
            search=search,
            category=category,
            category_id=category_id,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
            currency=currency,
        )

        total = int(
            session.execute(select(func.count(Transaction.id)).where(*conditions)).scalar_one()
        )

        sort_columns = {
            "date": Transaction.transaction_date,
            "amount": Transaction.amount,
            "category": func.lower(Transaction.category_name),
            "description": func.lower(Transaction.description),
            "created_at": Transaction.created_at,
        }
        primary_col = sort_columns.get(sort_by, Transaction.transaction_date)
        if sort_order == "asc":
            order_clauses = (primary_col.asc(), Transaction.id.asc())
        else:
            order_clauses = (primary_col.desc(), Transaction.id.desc())

        stmt = (
            select(Transaction)
            .where(*conditions)
            .order_by(*order_clauses)
            .offset(skip)
            .limit(limit)
        )
        items = list(session.execute(stmt).scalars().all())
        return items, total

    def get_by_id(
        self,
        session: Session,
        user_id: UUID,
        transaction_id: UUID,
        *,
        transaction_type: str | None = None,
    ) -> Transaction | None:
        conditions = [
            Transaction.id == transaction_id,
            Transaction.user_id == user_id,
            Transaction.deleted_at.is_(None),
        ]
        if transaction_type is not None:
            conditions.append(Transaction.transaction_type == transaction_type)
        stmt = select(Transaction).where(*conditions)
        return session.execute(stmt).scalar_one_or_none()

    def create(
        self,
        session: Session,
        user_id: UUID,
        *,
        transaction_type: str,
        description: str,
        category_name: str,
        category_id: UUID | None,
        amount: Decimal,
        currency: str,
        transaction_date: date,
    ) -> Transaction:
        tx = Transaction(
            user_id=user_id,
            category_id=category_id,
            transaction_type=transaction_type,
            description=description.strip(),
            category_name=category_name.strip(),
            amount=amount,
            currency=currency.upper(),
            transaction_date=transaction_date,
        )
        session.add(tx)
        try:
            session.flush()
        except IntegrityError as exc:
            raise_mapped_integrity_error(
                exc,
                fk_message="Referenced category or currency is invalid.",
                check_message="Transaction amount, currency, or category violates database constraints.",
            )
        session.refresh(tx)
        return tx

    def update(
        self,
        session: Session,
        tx: Transaction,
        *,
        description: str,
        category_name: str,
        category_id: UUID | None,
        amount: Decimal,
        currency: str,
        transaction_date: date,
    ) -> Transaction:
        tx.description = description.strip()
        tx.category_name = category_name.strip()
        tx.category_id = category_id
        tx.amount = amount
        tx.currency = currency.upper()
        tx.transaction_date = transaction_date
        try:
            session.flush()
        except IntegrityError as exc:
            raise_mapped_integrity_error(
                exc,
                fk_message="Referenced category or currency is invalid.",
                check_message="Transaction amount, currency, or category violates database constraints.",
            )
        session.refresh(tx)
        return tx

    def soft_delete(self, session: Session, tx: Transaction) -> None:
        tx.deleted_at = datetime.now(timezone.utc)
        session.flush()

    def sum_totals_by_type(
        self,
        session: Session,
        user_id: UUID,
        *,
        currency: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> tuple[Decimal, Decimal, int, int]:
        conditions = self._base_conditions(
            user_id,
            currency=currency,
            start_date=start_date,
            end_date=end_date,
        )
        stmt = (
            select(
                Transaction.transaction_type,
                func.coalesce(func.sum(Transaction.amount), 0),
                func.count(Transaction.id),
            )
            .where(*conditions)
            .group_by(Transaction.transaction_type)
        )
        income_total = Decimal("0")
        expense_total = Decimal("0")
        income_count = 0
        expense_count = 0
        for tx_type, total, count in session.execute(stmt).all():
            if tx_type == "income":
                income_total = Decimal(total)
                income_count = int(count)
            elif tx_type == "expense":
                expense_total = Decimal(total)
                expense_count = int(count)
        return income_total, expense_total, income_count, expense_count

    def list_recent(
        self,
        session: Session,
        user_id: UUID,
        *,
        currency: str,
        limit: int = 8,
    ) -> list[Transaction]:
        stmt = (
            select(Transaction)
            .where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
                Transaction.currency == currency.upper(),
            )
            .order_by(
                Transaction.transaction_date.desc(),
                Transaction.created_at.desc(),
                Transaction.id.desc(),
            )
            .limit(limit)
        )
        return list(session.execute(stmt).scalars().all())

    def aggregate_monthly(
        self,
        session: Session,
        user_id: UUID,
        *,
        currency: str,
        start_date: date,
        end_date: date,
    ) -> list[tuple[int, int, str, Decimal]]:
        year_expr = cast(func.extract("year", Transaction.transaction_date), Integer)
        month_expr = cast(func.extract("month", Transaction.transaction_date), Integer)
        stmt = (
            select(
                year_expr.label("year"),
                month_expr.label("month"),
                Transaction.transaction_type,
                func.coalesce(func.sum(Transaction.amount), 0).label("total"),
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.deleted_at.is_(None),
                Transaction.currency == currency.upper(),
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date,
            )
            .group_by(year_expr, month_expr, Transaction.transaction_type)
        )
        return [
            (int(year), int(month), str(tx_type), Decimal(total))
            for year, month, tx_type, total in session.execute(stmt).all()
        ]

    def aggregate_by_category(
        self,
        session: Session,
        user_id: UUID,
        *,
        currency: str,
        transaction_type: str = "expense",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[tuple[str, Decimal, int]]:
        conditions = self._base_conditions(
            user_id,
            transaction_type=transaction_type,
            currency=currency,
            start_date=start_date,
            end_date=end_date,
        )
        normalized_cat = func.lower(func.btrim(Transaction.category_name))
        total_expr = func.coalesce(func.sum(Transaction.amount), 0)
        stmt = (
            select(
                func.min(Transaction.category_name).label("category_label"),
                total_expr.label("total"),
                func.count(Transaction.id).label("tx_count"),
            )
            .where(*conditions)
            .group_by(normalized_cat)
            .order_by(total_expr.desc(), func.min(Transaction.category_name).asc())
        )
        return [
            (str(label), Decimal(total), int(count))
            for label, total, count in session.execute(stmt).all()
        ]

    def list_for_report(
        self,
        session: Session,
        user_id: UUID,
        *,
        currency: str,
        start_date: date | None = None,
        end_date: date | None = None,
        category: str | None = None,
        transaction_type: str | None = None,
    ) -> list[Transaction]:
        conditions = self._base_conditions(
            user_id,
            transaction_type=transaction_type,
            category=category,
            currency=currency,
            start_date=start_date,
            end_date=end_date,
        )
        stmt = (
            select(Transaction)
            .where(*conditions)
            .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
        )
        return list(session.execute(stmt).scalars().all())

    def list_currency_summaries(
        self,
        session: Session,
        user_id: UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[tuple[str, str, Decimal, int]]:
        conditions = self._base_conditions(
            user_id,
            start_date=start_date,
            end_date=end_date,
        )
        stmt = (
            select(
                Transaction.currency,
                Transaction.transaction_type,
                func.coalesce(func.sum(Transaction.amount), 0),
                func.count(Transaction.id),
            )
            .where(*conditions)
            .group_by(Transaction.currency, Transaction.transaction_type)
            .order_by(Transaction.currency.asc(), Transaction.transaction_type.asc())
        )
        return [
            (str(curr).strip().upper(), str(tx_type), Decimal(total), int(count))
            for curr, tx_type, total, count in session.execute(stmt).all()
        ]
