"""Business logic for dashboard, analytics, financial reports, and CSV export."""

import csv
from datetime import date
from decimal import Decimal
import io
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.exceptions import BadRequestError
from backend.app.repositories.budget_repo import BudgetRepository
from backend.app.repositories.currency_repo import CurrencyRepository
from backend.app.repositories.profile_repo import ProfileRepository
from backend.app.repositories.transaction_repo import TransactionRepository
from backend.app.schemas.insights import (
    BudgetPerformanceResponse,
    CategoryAnalyticsResponse,
    CategorySummaryItem,
    CurrencySummaryItem,
    DashboardSummaryResponse,
    FinancialReportResponse,
    IncomeExpenseComparisonResponse,
    MonthlyAnalyticsItem,
    MonthlyAnalyticsResponse,
    MonthlyTrendsResponse,
    RecentTransactionItem,
    ReportExpenseItem,
    ReportIncomeItem,
    ReportMonthlyBreakdownItem,
)
from backend.app.services.budget_service import BudgetService
from backend.app.services.common import (
    compute_percentage,
    month_bounds,
    parse_month,
    quantize_money,
    resolve_currency,
    sanitize_csv_cell,
    validate_date_range,
)


def _add_months(month_start: date, delta: int) -> date:
    zero_indexed = (month_start.year * 12 + (month_start.month - 1)) + delta
    year, month_zero = divmod(zero_indexed, 12)
    return date(year, month_zero + 1, 1)


def _iter_months(start_month: date, end_month: date) -> list[date]:
    months: list[date] = []
    cur = start_month
    while cur <= end_month:
        months.append(cur)
        cur = _add_months(cur, 1)
    return months


def _pct_change(current: Decimal, previous: Decimal | None) -> Decimal | None:
    if previous is None or previous <= 0:
        return None
    return compute_percentage(current - previous, previous)


class InsightsService:
    """Service layer for multi-currency-safe dashboard, analytics, and report endpoints."""

    def __init__(
        self,
        transaction_repo: TransactionRepository | None = None,
        budget_repo: BudgetRepository | None = None,
        currency_repo: CurrencyRepository | None = None,
        profile_repo: ProfileRepository | None = None,
    ) -> None:
        self.transaction_repo = transaction_repo or TransactionRepository()
        self.budget_repo = budget_repo or BudgetRepository()
        self.currency_repo = currency_repo or CurrencyRepository()
        self.profile_repo = profile_repo or ProfileRepository()
        self.budget_service = BudgetService(
            budget_repo=self.budget_repo,
            currency_repo=self.currency_repo,
            profile_repo=self.profile_repo,
        )

    def _build_currency_summaries(
        self,
        session: Session,
        user_id: UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[CurrencySummaryItem]:
        rows = self.transaction_repo.list_currency_summaries(
            session, user_id, start_date=start_date, end_date=end_date
        )
        grouped: dict[str, dict[str, Decimal | int]] = {}
        for code, tx_type, total, count in rows:
            bucket = grouped.setdefault(
                code,
                {
                    "income": Decimal("0"),
                    "expenses": Decimal("0"),
                    "income_count": 0,
                    "expense_count": 0,
                },
            )
            if tx_type == "income":
                bucket["income"] = Decimal(bucket["income"]) + total
                bucket["income_count"] = int(bucket["income_count"]) + count
            elif tx_type == "expense":
                bucket["expenses"] = Decimal(bucket["expenses"]) + total
                bucket["expense_count"] = int(bucket["expense_count"]) + count

        summaries: list[CurrencySummaryItem] = []
        for code, data in sorted(grouped.items()):
            curr = self.currency_repo.get_active(session, code)
            minor_unit = curr.minor_unit if curr is not None else 2
            inc = quantize_money(Decimal(data["income"]), minor_unit)
            exp = quantize_money(Decimal(data["expenses"]), minor_unit)
            summaries.append(
                CurrencySummaryItem(
                    currency=code,
                    income=inc,
                    expenses=exp,
                    balance=quantize_money(inc - exp, minor_unit),
                    income_count=int(data["income_count"]),
                    expense_count=int(data["expense_count"]),
                )
            )
        return summaries

    def _build_category_breakdown(
        self,
        session: Session,
        user_id: UUID,
        *,
        currency_code: str,
        minor_unit: int,
        transaction_type: str = "expense",
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> tuple[list[CategorySummaryItem], Decimal]:
        rows = self.transaction_repo.aggregate_by_category(
            session,
            user_id,
            currency=currency_code,
            transaction_type=transaction_type,
            start_date=start_date,
            end_date=end_date,
        )
        grand_total = quantize_money(
            sum((total for _, total, _ in rows), Decimal("0")),
            minor_unit,
        )
        items = [
            CategorySummaryItem(
                category=label,
                amount=quantize_money(total, minor_unit),
                transaction_count=count,
                percentage=compute_percentage(total, grand_total),
            )
            for label, total, count in rows
        ]
        return items, grand_total

    def _build_monthly_items(
        self,
        session: Session,
        user_id: UUID,
        *,
        currency_code: str,
        minor_unit: int,
        months: list[date],
    ) -> list[MonthlyAnalyticsItem]:
        if not months:
            return []
        start_date = months[0]
        _, end_date = month_bounds(months[-1])
        aggregated = self.transaction_repo.aggregate_monthly(
            session,
            user_id,
            currency=currency_code,
            start_date=start_date,
            end_date=end_date,
        )
        buckets: dict[tuple[int, int], dict[str, Decimal]] = {
            (m.year, m.month): {"income": Decimal("0"), "expenses": Decimal("0")}
            for m in months
        }
        for yr, mo, tx_type, total in aggregated:
            bucket = buckets.get((yr, mo))
            if bucket is not None and tx_type in ("income", "expense"):
                key = "income" if tx_type == "income" else "expenses"
                bucket[key] = bucket[key] + total

        items: list[MonthlyAnalyticsItem] = []
        prev_income: Decimal | None = None
        prev_expenses: Decimal | None = None
        for m in months:
            raw = buckets[(m.year, m.month)]
            inc = quantize_money(raw["income"], minor_unit)
            exp = quantize_money(raw["expenses"], minor_unit)
            bal = quantize_money(inc - exp, minor_unit)
            items.append(
                MonthlyAnalyticsItem(
                    month=m.strftime("%Y-%m"),
                    income=inc,
                    expenses=exp,
                    balance=bal,
                    savings_rate=compute_percentage(bal, inc) if inc > 0 else Decimal("0.00"),
                    income_change_pct=_pct_change(inc, prev_income),
                    expense_change_pct=_pct_change(exp, prev_expenses),
                )
            )
            prev_income = inc
            prev_expenses = exp
        return items

    def get_dashboard_summary(
        self,
        session: Session,
        user_id: UUID,
        *,
        month: str | None = None,
        currency: str | None = None,
    ) -> DashboardSummaryResponse:
        month_start = parse_month(month)
        m_start, m_end = month_bounds(month_start)
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit

        m_inc_raw, m_exp_raw, m_inc_cnt, m_exp_cnt = self.transaction_repo.sum_totals_by_type(
            session, user_id, currency=code, start_date=m_start, end_date=m_end
        )
        all_inc_raw, all_exp_raw, _, _ = self.transaction_repo.sum_totals_by_type(
            session, user_id, currency=code
        )

        m_inc = quantize_money(m_inc_raw, minor_unit)
        m_exp = quantize_money(m_exp_raw, minor_unit)
        all_inc = quantize_money(all_inc_raw, minor_unit)
        all_exp = quantize_money(all_exp_raw, minor_unit)

        recent_rows = self.transaction_repo.list_recent(
            session, user_id, currency=code, limit=8
        )
        recent = [
            RecentTransactionItem(
                id=str(tx.id),
                type=tx.transaction_type,
                description=tx.description,
                category=tx.category_name,
                amount=quantize_money(Decimal(tx.amount), minor_unit),
                currency=tx.currency.strip().upper(),
                date=tx.transaction_date.isoformat(),
            )
            for tx in recent_rows
        ]

        expense_categories, _ = self._build_category_breakdown(
            session,
            user_id,
            currency_code=code,
            minor_unit=minor_unit,
            transaction_type="expense",
            start_date=m_start,
            end_date=m_end,
        )

        monthly_budgets = self.budget_repo.list_budgets(
            session, user_id, budget_month=month_start, currency=code
        )
        budget_views = self.budget_service.build_budget_views(
            session, user_id, monthly_budgets
        )
        budget_summary = BudgetService.summarize_budgets(budget_views, minor_unit)

        return DashboardSummaryResponse(
            month=month_start.strftime("%Y-%m"),
            currency=code,
            currency_symbol=curr.symbol,
            income=m_inc,
            expenses=m_exp,
            balance=quantize_money(m_inc - m_exp, minor_unit),
            all_time_income=all_inc,
            all_time_expenses=all_exp,
            all_time_balance=quantize_money(all_inc - all_exp, minor_unit),
            transaction_count=m_inc_cnt + m_exp_cnt,
            recent_transactions=recent,
            expense_categories=expense_categories,
            budget_summary=budget_summary,
            budget_utilization=budget_views,
            currency_summaries=self._build_currency_summaries(session, user_id),
        )

    def get_monthly_analytics(
        self,
        session: Session,
        user_id: UUID,
        *,
        year: int,
        currency: str | None = None,
    ) -> MonthlyAnalyticsResponse:
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit
        months = [date(year, mo, 1) for mo in range(1, 13)]
        items = self._build_monthly_items(
            session,
            user_id,
            currency_code=code,
            minor_unit=minor_unit,
            months=months,
        )
        total_inc = quantize_money(
            sum((Decimal(i.income) for i in items), Decimal("0")), minor_unit
        )
        total_exp = quantize_money(
            sum((Decimal(i.expenses) for i in items), Decimal("0")), minor_unit
        )
        return MonthlyAnalyticsResponse(
            year=year,
            currency=code,
            total_income=total_inc,
            total_expenses=total_exp,
            net_balance=quantize_money(total_inc - total_exp, minor_unit),
            items=items,
        )

    def get_monthly_trends(
        self,
        session: Session,
        user_id: UUID,
        *,
        start_month: str | None = None,
        end_month: str | None = None,
        months_count: int = 6,
        currency: str | None = None,
    ) -> MonthlyTrendsResponse:
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit

        if start_month is not None or end_month is not None:
            end_dt = parse_month(end_month)
            start_dt = (
                parse_month(start_month)
                if start_month is not None
                else _add_months(end_dt, -(months_count - 1))
            )
        else:
            end_dt = parse_month(None)
            start_dt = _add_months(end_dt, -(months_count - 1))

        if start_dt > end_dt:
            raise BadRequestError("start_month cannot be after end_month.")

        months = _iter_months(start_dt, end_dt)
        if len(months) > 60:
            raise BadRequestError("Monthly trend window cannot exceed 60 months.")

        items = self._build_monthly_items(
            session,
            user_id,
            currency_code=code,
            minor_unit=minor_unit,
            months=months,
        )
        return MonthlyTrendsResponse(
            start_month=start_dt.strftime("%Y-%m"),
            end_month=end_dt.strftime("%Y-%m"),
            currency=code,
            items=items,
        )

    def get_category_analytics(
        self,
        session: Session,
        user_id: UUID,
        *,
        month: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        transaction_type: str = "expense",
        currency: str | None = None,
    ) -> CategoryAnalyticsResponse:
        validate_date_range(start_date, end_date)
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit

        selected_month: str | None = None
        if start_date is None and end_date is None:
            m_start = parse_month(month)
            selected_month = m_start.strftime("%Y-%m")
            q_start, q_end = month_bounds(m_start)
        else:
            q_start, q_end = start_date, end_date
            selected_month = month

        items, grand_total = self._build_category_breakdown(
            session,
            user_id,
            currency_code=code,
            minor_unit=minor_unit,
            transaction_type=transaction_type,
            start_date=q_start,
            end_date=q_end,
        )
        return CategoryAnalyticsResponse(
            month=selected_month,
            start_date=q_start.isoformat() if q_start else None,
            end_date=q_end.isoformat() if q_end else None,
            transaction_type=transaction_type,
            currency=code,
            total_amount=grand_total,
            items=items,
        )

    def get_budget_performance(
        self,
        session: Session,
        user_id: UUID,
        *,
        month: str | None = None,
        currency: str | None = None,
    ) -> BudgetPerformanceResponse:
        month_start = parse_month(month)
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit

        rows = self.budget_repo.list_budgets(
            session, user_id, budget_month=month_start, currency=code
        )
        items = self.budget_service.build_budget_views(session, user_id, rows)
        summary = BudgetService.summarize_budgets(items, minor_unit)
        return BudgetPerformanceResponse(
            month=month_start.strftime("%Y-%m"),
            currency=code,
            summary=summary,
            items=items,
        )

    def get_income_expense_comparison(
        self,
        session: Session,
        user_id: UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        month: str | None = None,
        currency: str | None = None,
    ) -> IncomeExpenseComparisonResponse:
        q_start, q_end = self._resolve_report_dates(start_date, end_date, month)
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit

        inc_raw, exp_raw, inc_cnt, exp_cnt = self.transaction_repo.sum_totals_by_type(
            session, user_id, currency=code, start_date=q_start, end_date=q_end
        )
        inc = quantize_money(inc_raw, minor_unit)
        exp = quantize_money(exp_raw, minor_unit)
        net = quantize_money(inc - exp, minor_unit)

        return IncomeExpenseComparisonResponse(
            start_date=q_start.isoformat() if q_start else None,
            end_date=q_end.isoformat() if q_end else None,
            currency=code,
            total_income=inc,
            total_expenses=exp,
            net_balance=net,
            savings_rate=compute_percentage(net, inc) if inc > 0 else Decimal("0.00"),
            expense_to_income_ratio=compute_percentage(exp, inc) if inc > 0 else Decimal("0.00"),
            income_count=inc_cnt,
            expense_count=exp_cnt,
            currency_summaries=self._build_currency_summaries(
                session, user_id, start_date=q_start, end_date=q_end
            ),
        )

    @staticmethod
    def _resolve_report_dates(
        start_date: date | None,
        end_date: date | None,
        month: str | None,
    ) -> tuple[date | None, date | None]:
        validate_date_range(start_date, end_date)
        if month is not None:
            if start_date is not None or end_date is not None:
                raise BadRequestError("Provide either 'month' or 'start_date'/'end_date', not both.")
            return month_bounds(parse_month(month))
        return start_date, end_date

    def get_financial_report(
        self,
        session: Session,
        user_id: UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        month: str | None = None,
        category: str | None = None,
        transaction_type: str | None = None,
        currency: str | None = None,
    ) -> FinancialReportResponse:
        q_start, q_end = self._resolve_report_dates(start_date, end_date, month)
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit

        rows = self.transaction_repo.list_for_report(
            session,
            user_id,
            currency=code,
            start_date=q_start,
            end_date=q_end,
            category=category,
            transaction_type=transaction_type,
        )

        expenses: list[ReportExpenseItem] = []
        income: list[ReportIncomeItem] = []
        total_expenses = Decimal("0")
        total_income = Decimal("0")
        monthly_map: dict[str, dict[str, Decimal]] = {}
        cat_map: dict[str, tuple[str, Decimal, int]] = {}

        for tx in rows:
            amt = quantize_money(Decimal(tx.amount), minor_unit)
            m_key = tx.transaction_date.strftime("%Y-%m")
            m_bucket = monthly_map.setdefault(
                m_key, {"income": Decimal("0"), "expenses": Decimal("0")}
            )
            if tx.transaction_type == "expense":
                total_expenses += amt
                m_bucket["expenses"] += amt
                expenses.append(
                    ReportExpenseItem(
                        id=str(tx.id),
                        description=tx.description,
                        category=tx.category_name,
                        amount=amt,
                        currency=code,
                        date=tx.transaction_date.isoformat(),
                    )
                )
                norm_cat = tx.category_name.strip().lower()
                label, cur_amt, cur_cnt = cat_map.get(
                    norm_cat, (tx.category_name, Decimal("0"), 0)
                )
                cat_map[norm_cat] = (label, cur_amt + amt, cur_cnt + 1)
            else:
                total_income += amt
                m_bucket["income"] += amt
                income.append(
                    ReportIncomeItem(
                        id=str(tx.id),
                        description=tx.description,
                        source=tx.category_name,
                        amount=amt,
                        currency=code,
                        date=tx.transaction_date.isoformat(),
                    )
                )

        q_total_exp = quantize_money(total_expenses, minor_unit)
        q_total_inc = quantize_money(total_income, minor_unit)

        category_breakdown = [
            CategorySummaryItem(
                category=label,
                amount=quantize_money(amt, minor_unit),
                transaction_count=cnt,
                percentage=compute_percentage(amt, q_total_exp),
            )
            for label, amt, cnt in sorted(
                cat_map.values(), key=lambda x: x[1], reverse=True
            )
        ]

        monthly_breakdown = [
            ReportMonthlyBreakdownItem(
                month=m_key,
                income=quantize_money(vals["income"], minor_unit),
                expenses=quantize_money(vals["expenses"], minor_unit),
                balance=quantize_money(vals["income"] - vals["expenses"], minor_unit),
            )
            for m_key, vals in sorted(monthly_map.items())
        ]

        return FinancialReportResponse(
            currency=code,
            start_date=q_start.isoformat() if q_start else None,
            end_date=q_end.isoformat() if q_end else None,
            total_income=q_total_inc,
            total_expenses=q_total_exp,
            net_balance=quantize_money(q_total_inc - q_total_exp, minor_unit),
            income_count=len(income),
            expense_count=len(expenses),
            expenses=expenses,
            income=income,
            category_breakdown=category_breakdown,
            monthly_breakdown=monthly_breakdown,
            currency_summaries=self._build_currency_summaries(
                session, user_id, start_date=q_start, end_date=q_end
            ),
        )

    def export_report_csv(
        self,
        session: Session,
        user_id: UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        month: str | None = None,
        category: str | None = None,
        transaction_type: str | None = None,
        currency: str | None = None,
    ) -> str:
        q_start, q_end = self._resolve_report_dates(start_date, end_date, month)
        curr = resolve_currency(
            session, self.currency_repo, self.profile_repo, user_id, currency
        )
        code = curr.code.strip().upper()
        minor_unit = curr.minor_unit

        rows = self.transaction_repo.list_for_report(
            session,
            user_id,
            currency=code,
            start_date=q_start,
            end_date=q_end,
            category=category,
            transaction_type=transaction_type,
        )

        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(
            ["Type", "ID", "Description", "Category/Source", "Currency", "Date", "Amount"]
        )
        for tx in rows:
            amt = quantize_money(Decimal(tx.amount), minor_unit)
            writer.writerow(
                [
                    "Income" if tx.transaction_type == "income" else "Expense",
                    str(tx.id),
                    sanitize_csv_cell(tx.description),
                    sanitize_csv_cell(tx.category_name),
                    code,
                    tx.transaction_date.isoformat(),
                    format(amt, "f"),
                ]
            )
        return buffer.getvalue()
