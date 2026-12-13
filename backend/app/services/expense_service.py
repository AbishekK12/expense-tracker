"""Business logic for expense transactions."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.transaction import Transaction
from backend.app.repositories.category_repo import CategoryRepository
from backend.app.repositories.currency_repo import CurrencyRepository
from backend.app.repositories.profile_repo import ProfileRepository
from backend.app.repositories.transaction_repo import TransactionRepository
from backend.app.schemas.expense import (
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseResponse,
    ExpenseUpdate,
)
from backend.app.services.transaction_base import TransactionLedgerService


def _to_expense_response(tx: Transaction, amount: Decimal) -> ExpenseResponse:
    return ExpenseResponse(
        id=str(tx.id),
        description=tx.description,
        amount=amount,
        category=tx.category_name,
        category_id=str(tx.category_id) if tx.category_id else None,
        currency=tx.currency.strip().upper(),
        expense_date=tx.transaction_date,
        created_at=tx.created_at,
        updated_at=tx.updated_at,
    )


class ExpenseService:
    """Service layer for expense CRUD, filtering, sorting, and pagination."""

    def __init__(
        self,
        transaction_repo: TransactionRepository | None = None,
        category_repo: CategoryRepository | None = None,
        currency_repo: CurrencyRepository | None = None,
        profile_repo: ProfileRepository | None = None,
    ) -> None:
        self._ledger = TransactionLedgerService(
            transaction_type="expense",
            not_found_message="Expense not found.",
            transaction_repo=transaction_repo,
            category_repo=category_repo,
            currency_repo=currency_repo,
            profile_repo=profile_repo,
        )

    def list_expenses(
        self,
        session: Session,
        user_id: UUID,
        *,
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
    ) -> ExpenseListResponse:
        items, total, resolved_currency = self._ledger.list_records(
            session,
            user_id,
            mapper=_to_expense_response,
            search=search,
            category=category,
            category_id=category_id,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
            currency=currency,
            sort_by=sort_by,
            sort_order=sort_order,
            skip=skip,
            limit=limit,
        )
        return ExpenseListResponse(
            items=items,
            total=total,
            currency=resolved_currency,
            skip=skip,
            limit=limit,
            has_more=(skip + len(items)) < total,
        )

    def get_expense(
        self, session: Session, user_id: UUID, expense_id: UUID
    ) -> ExpenseResponse:
        return self._ledger.get_record(
            session, user_id, expense_id, mapper=_to_expense_response
        )

    def create_expense(
        self, session: Session, user_id: UUID, payload: ExpenseCreate
    ) -> ExpenseResponse:
        return self._ledger.create_record(
            session,
            user_id,
            description=payload.description,
            category_name=payload.category,
            category_id=payload.category_id,
            amount=payload.amount,
            currency_code=payload.currency,
            transaction_date=payload.expense_date,
            mapper=_to_expense_response,
        )

    def update_expense(
        self,
        session: Session,
        user_id: UUID,
        expense_id: UUID,
        payload: ExpenseUpdate,
    ) -> ExpenseResponse:
        return self._ledger.update_record(
            session,
            user_id,
            expense_id,
            description=payload.description,
            category_name=payload.category,
            category_id=payload.category_id,
            amount=payload.amount,
            currency_code=payload.currency,
            transaction_date=payload.expense_date,
            mapper=_to_expense_response,
        )

    def delete_expense(
        self, session: Session, user_id: UUID, expense_id: UUID
    ) -> None:
        self._ledger.delete_record(session, user_id, expense_id)
