"""Pydantic v2 schema exports for PaisaFlow."""

from backend.app.schemas.budget import (
    BudgetCreate,
    BudgetListResponse,
    BudgetResponse,
    BudgetUpdate,
)
from backend.app.schemas.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryUpdate,
)
from backend.app.schemas.common import ErrorResponse
from backend.app.schemas.expense import (
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseResponse,
    ExpenseUpdate,
)
from backend.app.schemas.income import (
    IncomeCreate,
    IncomeListResponse,
    IncomeResponse,
    IncomeUpdate,
)
from backend.app.schemas.insights import (
    BudgetPerformanceResponse,
    CategoryAnalyticsResponse,
    DashboardSummaryResponse,
    FinancialReportResponse,
    IncomeExpenseComparisonResponse,
    MonthlyAnalyticsResponse,
    MonthlyTrendsResponse,
)

__all__ = [
    "BudgetCreate",
    "BudgetListResponse",
    "BudgetPerformanceResponse",
    "BudgetResponse",
    "BudgetUpdate",
    "CategoryAnalyticsResponse",
    "CategoryCreate",
    "CategoryListResponse",
    "CategoryResponse",
    "CategoryUpdate",
    "DashboardSummaryResponse",
    "ErrorResponse",
    "ExpenseCreate",
    "ExpenseListResponse",
    "ExpenseResponse",
    "ExpenseUpdate",
    "FinancialReportResponse",
    "IncomeCreate",
    "IncomeExpenseComparisonResponse",
    "IncomeListResponse",
    "IncomeResponse",
    "IncomeUpdate",
    "MonthlyAnalyticsResponse",
    "MonthlyTrendsResponse",
]
