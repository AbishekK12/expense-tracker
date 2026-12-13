"""Business logic for monthly category budgets with exact Decimal math."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.exceptions import NotFoundError
from backend.app.models.budget import Budget
from backend.app.repositories.budget_repo import BudgetRepository
from backend.app.repositories.category_repo import CategoryRepository
from backend.app.repositories.currency_repo import CurrencyRepository
from backend.app.repositories.profile_repo import ProfileRepository
from backend.app.schemas.budget import (
    BudgetCreate,
    BudgetListResponse,
    BudgetResponse,
    BudgetUpdate,
)
from backend.app.schemas.insights import BudgetAggregateSummary
from backend.app.services.common import (
    compute_percentage,
    parse_month,
    quantize_money,
    resolve_currency,
    resolve_transaction_category,
    validate_and_quantize_amount,
)


class BudgetService:
    """Service layer for monthly budget CRUD and utilization calculations."""

    def __init__(
        self,
        budget_repo: BudgetRepository | None = None,
        category_repo: CategoryRepository | None = None,
        currency_repo: CurrencyRepository | None = None,
        profile_repo: ProfileRepository | None = None,
    ) -> None:
        self.budget_repo = budget_repo or BudgetRepository()
        self.category_repo = category_repo or CategoryRepository()
        self.currency_repo = currency_repo or CurrencyRepository()
        self.profile_repo = profile_repo or ProfileRepository()

    def _build_budget_response(
        self,
        budget: Budget,
        raw_spent: Decimal,
        minor_unit: int,
    ) -> BudgetResponse:
        zero = quantize_money(Decimal("0"), minor_unit)
        amount = quantize_money(Decimal(budget.amount), minor_unit)
        spent = quantize_money(raw_spent, minor_unit)
        remaining = quantize_money(max(amount - spent, Decimal("0")), minor_unit)
        overspent = quantize_money(max(spent - amount, Decimal("0")), minor_unit)
        utilization_pct = compute_percentage(spent, amount)
        return BudgetResponse(
            id=str(budget.id),
            category=budget.category_name,
            category_id=str(budget.category_id) if budget.category_id else None,
            month=budget.budget_month.strftime("%Y-%m"),
            amount=amount,
            spent=spent if spent > 0 else zero,
            remaining=remaining,
            overspent=overspent,
            utilization_percent=utilization_pct,
            over_budget=spent > amount,
            currency=budget.currency.strip().upper(),
            created_at=budget.created_at,
            updated_at=budget.updated_at,
        )

    def _resolve_minor_unit_map(
        self, session: Session, budgets: list[Budget]
    ) -> dict[str, int]:
        cache: dict[str, int] = {}
        for budget in budgets:
            code = budget.currency.strip().upper()
            if code not in cache:
                curr = self.currency_repo.get_active(session, code)
                cache[code] = curr.minor_unit if curr is not None else 2
        return cache

    def build_budget_views(
        self,
        session: Session,
        user_id: UUID,
        budgets: list[Budget],
    ) -> list[BudgetResponse]:
        if not budgets:
            return []
        spent_map = self.budget_repo.compute_spent_for_budgets(session, user_id, budgets)
        minor_units = self._resolve_minor_unit_map(session, budgets)
        return [
            self._build_budget_response(
                budget,
                spent_map.get(budget.id, Decimal("0")),
                minor_units.get(budget.currency.strip().upper(), 2),
            )
            for budget in budgets
        ]

    @staticmethod
    def summarize_budgets(
        items: list[BudgetResponse], minor_unit: int
    ) -> BudgetAggregateSummary:
        total_budgeted = quantize_money(
            sum((Decimal(item.amount) for item in items), Decimal("0")),
            minor_unit,
        )
        total_spent = quantize_money(
            sum((Decimal(item.spent) for item in items), Decimal("0")),
            minor_unit,
        )
        total_remaining = quantize_money(
            max(total_budgeted - total_spent, Decimal("0")),
            minor_unit,
        )
        total_overspent = quantize_money(
            sum((Decimal(item.overspent) for item in items), Decimal("0")),
            minor_unit,
        )
        return BudgetAggregateSummary(
            total_budgeted=total_budgeted,
            total_spent=total_spent,
            total_remaining=total_remaining,
            total_overspent=total_overspent,
            utilization_percent=compute_percentage(total_spent, total_budgeted),
            over_budget_count=sum(1 for item in items if item.over_budget),
            budget_count=len(items),
        )

    def list_budgets(
        self,
        session: Session,
        user_id: UUID,
        *,
        month: str | None = None,
        category: str | None = None,
        currency: str | None = None,
        over_budget: bool | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> BudgetListResponse:
        budget_month = parse_month(month) if month is not None else None
        normalized_currency = currency.strip().upper() if currency else None
        rows = self.budget_repo.list_budgets(
            session,
            user_id,
            budget_month=budget_month,
            category=category,
            currency=normalized_currency,
        )
        views = self.build_budget_views(session, user_id, rows)
        if over_budget is not None:
            views = [item for item in views if item.over_budget is over_budget]

        total = len(views)
        page = views[skip : skip + limit]
        return BudgetListResponse(
            items=page,
            total=total,
            skip=skip,
            limit=limit,
            has_more=(skip + len(page)) < total,
        )

    def get_budget(
        self, session: Session, user_id: UUID, budget_id: UUID
    ) -> BudgetResponse:
        budget = self.budget_repo.get_by_id(session, user_id, budget_id)
        if budget is None:
            raise NotFoundError("Budget not found.")
        return self.build_budget_views(session, user_id, [budget])[0]

    def create_budget(
        self, session: Session, user_id: UUID, payload: BudgetCreate
    ) -> BudgetResponse:
        budget_month = parse_month(payload.month)
        currency = resolve_currency(
            session,
            self.currency_repo,
            self.profile_repo,
            user_id,
            payload.currency,
        )
        resolved_code = currency.code.strip().upper()
        quantized_amount = validate_and_quantize_amount(
            payload.amount, currency.minor_unit, resolved_code
        )
        resolved_cat_id, resolved_label = resolve_transaction_category(
            session,
            self.category_repo,
            user_id,
            target_kind="expense",
            category_name=payload.category,
            category_id=payload.category_id,
        )
        budget = self.budget_repo.create(
            session,
            user_id,
            category_id=resolved_cat_id,
            category_name=resolved_label,
            budget_month=budget_month,
            amount=quantized_amount,
            currency=resolved_code,
        )
        return self.build_budget_views(session, user_id, [budget])[0]

    def update_budget(
        self,
        session: Session,
        user_id: UUID,
        budget_id: UUID,
        payload: BudgetUpdate,
    ) -> BudgetResponse:
        budget = self.budget_repo.get_by_id(session, user_id, budget_id)
        if budget is None:
            raise NotFoundError("Budget not found.")

        budget_month = parse_month(payload.month)
        effective_currency_code = payload.currency or budget.currency.strip().upper()
        currency = resolve_currency(
            session,
            self.currency_repo,
            self.profile_repo,
            user_id,
            effective_currency_code,
        )
        resolved_code = currency.code.strip().upper()
        quantized_amount = validate_and_quantize_amount(
            payload.amount, currency.minor_unit, resolved_code
        )
        resolved_cat_id, resolved_label = resolve_transaction_category(
            session,
            self.category_repo,
            user_id,
            target_kind="expense",
            category_name=payload.category,
            category_id=payload.category_id,
            existing_category_id=budget.category_id,
        )
        updated = self.budget_repo.update(
            session,
            budget,
            category_id=resolved_cat_id,
            category_name=resolved_label,
            budget_month=budget_month,
            amount=quantized_amount,
            currency=resolved_code,
        )
        return self.build_budget_views(session, user_id, [updated])[0]

    def delete_budget(
        self, session: Session, user_id: UUID, budget_id: UUID
    ) -> None:
        budget = self.budget_repo.get_by_id(session, user_id, budget_id)
        if budget is None:
            raise NotFoundError("Budget not found.")
        self.budget_repo.soft_delete(session, budget)
