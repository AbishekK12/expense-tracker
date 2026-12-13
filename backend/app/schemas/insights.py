"""Pydantic v2 response schemas for dashboard, analytics, and reports."""

from pydantic import BaseModel

from backend.app.schemas.budget import BudgetResponse
from backend.app.schemas.common import MoneyFloat


class RecentTransactionItem(BaseModel):
    id: str
    type: str
    description: str
    category: str
    amount: MoneyFloat
    currency: str
    date: str


class CategorySummaryItem(BaseModel):
    category: str
    amount: MoneyFloat
    transaction_count: int = 0
    percentage: MoneyFloat


class CurrencySummaryItem(BaseModel):
    currency: str
    income: MoneyFloat
    expenses: MoneyFloat
    balance: MoneyFloat
    income_count: int
    expense_count: int


class BudgetAggregateSummary(BaseModel):
    total_budgeted: MoneyFloat
    total_spent: MoneyFloat
    total_remaining: MoneyFloat
    total_overspent: MoneyFloat
    utilization_percent: MoneyFloat
    over_budget_count: int
    budget_count: int


class DashboardSummaryResponse(BaseModel):
    month: str
    currency: str
    currency_symbol: str
    income: MoneyFloat
    expenses: MoneyFloat
    balance: MoneyFloat
    all_time_income: MoneyFloat
    all_time_expenses: MoneyFloat
    all_time_balance: MoneyFloat
    transaction_count: int
    recent_transactions: list[RecentTransactionItem]
    expense_categories: list[CategorySummaryItem]
    budget_summary: BudgetAggregateSummary
    budget_utilization: list[BudgetResponse]
    currency_summaries: list[CurrencySummaryItem]


class MonthlyAnalyticsItem(BaseModel):
    month: str
    income: MoneyFloat
    expenses: MoneyFloat
    balance: MoneyFloat
    savings_rate: MoneyFloat
    income_change_pct: MoneyFloat | None = None
    expense_change_pct: MoneyFloat | None = None


class MonthlyAnalyticsResponse(BaseModel):
    year: int
    currency: str
    total_income: MoneyFloat
    total_expenses: MoneyFloat
    net_balance: MoneyFloat
    items: list[MonthlyAnalyticsItem]


class MonthlyTrendsResponse(BaseModel):
    start_month: str
    end_month: str
    currency: str
    items: list[MonthlyAnalyticsItem]


class CategoryAnalyticsResponse(BaseModel):
    month: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    transaction_type: str = "expense"
    currency: str
    total_amount: MoneyFloat
    items: list[CategorySummaryItem]


class BudgetPerformanceResponse(BaseModel):
    month: str
    currency: str
    summary: BudgetAggregateSummary
    items: list[BudgetResponse]


class IncomeExpenseComparisonResponse(BaseModel):
    start_date: str | None = None
    end_date: str | None = None
    currency: str
    total_income: MoneyFloat
    total_expenses: MoneyFloat
    net_balance: MoneyFloat
    savings_rate: MoneyFloat
    expense_to_income_ratio: MoneyFloat
    income_count: int
    expense_count: int
    currency_summaries: list[CurrencySummaryItem]


class ReportExpenseItem(BaseModel):
    id: str
    description: str
    category: str
    amount: MoneyFloat
    currency: str
    date: str


class ReportIncomeItem(BaseModel):
    id: str
    description: str
    source: str
    amount: MoneyFloat
    currency: str
    date: str


class ReportMonthlyBreakdownItem(BaseModel):
    month: str
    income: MoneyFloat
    expenses: MoneyFloat
    balance: MoneyFloat


class FinancialReportResponse(BaseModel):
    currency: str
    start_date: str | None = None
    end_date: str | None = None
    total_income: MoneyFloat
    total_expenses: MoneyFloat
    net_balance: MoneyFloat
    income_count: int
    expense_count: int
    expenses: list[ReportExpenseItem]
    income: list[ReportIncomeItem]
    category_breakdown: list[CategorySummaryItem]
    monthly_breakdown: list[ReportMonthlyBreakdownItem]
    currency_summaries: list[CurrencySummaryItem]
