"""Shared business logic for unified expense and income ledger operations."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TypeVar
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.exceptions import NotFoundError
from backend.app.models.transaction import Transaction
from backend.app.repositories.category_repo import CategoryRepository
from backend.app.repositories.currency_repo import CurrencyRepository
from backend.app.repositories.profile_repo import ProfileRepository
from backend.app.repositories.transaction_repo import TransactionRepository
from backend.app.services.common import (
    quantize_money,
    resolve_currency,
    resolve_transaction_category,
    validate_amount_range,
    validate_and_quantize_amount,
    validate_date_range,
)

TResponse = TypeVar("TResponse")


class TransactionLedgerService:
    """Shared service operations for expense and income endpoints on public.transactions."""

    def __init__(
        self,
        *,
        transaction_type: str,
        not_found_message: str,
        transaction_repo: TransactionRepository | None = None,
        category_repo: CategoryRepository | None = None,
        currency_repo: CurrencyRepository | None = None,
        profile_repo: ProfileRepository | None = None,
    ) -> None:
        self.transaction_type = transaction_type
        self.not_found_message = not_found_message
        self.transaction_repo = transaction_repo or TransactionRepository()
        self.category_repo = category_repo or CategoryRepository()
        self.currency_repo = currency_repo or CurrencyRepository()
        self.profile_repo = profile_repo or ProfileRepository()

    def _quantize_for_tx(self, session: Session, tx: Transaction) -> Decimal:
        currency = self.currency_repo.get_active(session, tx.currency)
        minor_unit = currency.minor_unit if currency is not None else 2
        return quantize_money(Decimal(tx.amount), minor_unit)

    def list_records(
        self,
        session: Session,
        user_id: UUID,
        *,
        mapper: Callable[[Transaction, Decimal], TResponse],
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
    ) -> tuple[list[TResponse], int, str]:
        validate_date_range(start_date, end_date)
        validate_amount_range(min_amount, max_amount)

        display_currency = resolve_currency(
            session,
            self.currency_repo,
            self.profile_repo,
            user_id,
            currency,
        )

        rows, total = self.transaction_repo.list_transactions(
            session,
            user_id,
            transaction_type=self.transaction_type,
            search=search,
            category=category,
            category_id=category_id,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
            currency=currency.strip().upper() if currency else None,
            sort_by=sort_by,
            sort_order=sort_order,
            skip=skip,
            limit=limit,
        )

        minor_unit_cache: dict[str, int] = {
            display_currency.code.strip().upper(): display_currency.minor_unit
        }
        items: list[TResponse] = []
        for row in rows:
            code = row.currency.strip().upper()
            if code not in minor_unit_cache:
                curr_obj = self.currency_repo.get_active(session, code)
                minor_unit_cache[code] = curr_obj.minor_unit if curr_obj else 2
            quantized = quantize_money(Decimal(row.amount), minor_unit_cache[code])
            items.append(mapper(row, quantized))

        return items, total, display_currency.code.strip().upper()

    def get_record(
        self,
        session: Session,
        user_id: UUID,
        record_id: UUID,
        *,
        mapper: Callable[[Transaction, Decimal], TResponse],
    ) -> TResponse:
        tx = self.transaction_repo.get_by_id(
            session, user_id, record_id, transaction_type=self.transaction_type
        )
        if tx is None:
            raise NotFoundError(self.not_found_message)
        return mapper(tx, self._quantize_for_tx(session, tx))

    def create_record(
        self,
        session: Session,
        user_id: UUID,
        *,
        description: str,
        category_name: str | None,
        category_id: UUID | None,
        amount: Decimal,
        currency_code: str | None,
        transaction_date: date,
        mapper: Callable[[Transaction, Decimal], TResponse],
    ) -> TResponse:
        currency = resolve_currency(
            session,
            self.currency_repo,
            self.profile_repo,
            user_id,
            currency_code,
        )
        resolved_code = currency.code.strip().upper()
        quantized_amount = validate_and_quantize_amount(
            amount, currency.minor_unit, resolved_code
        )
        resolved_cat_id, resolved_label = resolve_transaction_category(
            session,
            self.category_repo,
            user_id,
            target_kind=self.transaction_type,
            category_name=category_name,
            category_id=category_id,
        )
        tx = self.transaction_repo.create(
            session,
            user_id,
            transaction_type=self.transaction_type,
            description=description,
            category_name=resolved_label,
            category_id=resolved_cat_id,
            amount=quantized_amount,
            currency=resolved_code,
            transaction_date=transaction_date,
        )
        return mapper(tx, quantized_amount)

    def update_record(
        self,
        session: Session,
        user_id: UUID,
        record_id: UUID,
        *,
        description: str,
        category_name: str | None,
        category_id: UUID | None,
        amount: Decimal,
        currency_code: str | None,
        transaction_date: date,
        mapper: Callable[[Transaction, Decimal], TResponse],
    ) -> TResponse:
        tx = self.transaction_repo.get_by_id(
            session, user_id, record_id, transaction_type=self.transaction_type
        )
        if tx is None:
            raise NotFoundError(self.not_found_message)

        effective_currency_code = currency_code or tx.currency.strip().upper()
        currency = resolve_currency(
            session,
            self.currency_repo,
            self.profile_repo,
            user_id,
            effective_currency_code,
        )
        resolved_code = currency.code.strip().upper()
        quantized_amount = validate_and_quantize_amount(
            amount, currency.minor_unit, resolved_code
        )

        # Preserve historical archived category_id if unchanged and caller passes same label
        if (
            category_id is None
            and tx.category_id is not None
            and category_name is not None
            and category_name.strip().lower() == tx.category_name.strip().lower()
        ):
            existing_cat = self.category_repo.get_by_id(
                session, user_id, tx.category_id, include_archived=True
            )
            if existing_cat is not None and existing_cat.is_archived:
                resolved_cat_id = existing_cat.id
                resolved_label = category_name.strip()
            else:
                resolved_cat_id, resolved_label = resolve_transaction_category(
                    session,
                    self.category_repo,
                    user_id,
                    target_kind=self.transaction_type,
                    category_name=category_name,
                    category_id=None,
                    existing_category_id=tx.category_id,
                )
        else:
            resolved_cat_id, resolved_label = resolve_transaction_category(
                session,
                self.category_repo,
                user_id,
                target_kind=self.transaction_type,
                category_name=category_name,
                category_id=category_id,
                existing_category_id=tx.category_id,
            )

        updated = self.transaction_repo.update(
            session,
            tx,
            description=description,
            category_name=resolved_label,
            category_id=resolved_cat_id,
            amount=quantized_amount,
            currency=resolved_code,
            transaction_date=transaction_date,
        )
        return mapper(updated, quantized_amount)

    def delete_record(
        self,
        session: Session,
        user_id: UUID,
        record_id: UUID,
    ) -> None:
        tx = self.transaction_repo.get_by_id(
            session, user_id, record_id, transaction_type=self.transaction_type
        )
        if tx is None:
            raise NotFoundError(self.not_found_message)
        self.transaction_repo.soft_delete(session, tx)
