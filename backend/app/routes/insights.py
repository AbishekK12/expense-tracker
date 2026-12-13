"""FastAPI routes for dashboard summaries, analytics, financial reports, and CSV export."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from backend.app.auth import AuthenticatedUser, get_current_user
from backend.app.database import get_db_session
from backend.app.schemas.insights import (
    BudgetPerformanceResponse,
    CategoryAnalyticsResponse,
    DashboardSummaryResponse,
    FinancialReportResponse,
    IncomeExpenseComparisonResponse,
    MonthlyAnalyticsResponse,
    MonthlyTrendsResponse,
)
from backend.app.services.insights_service import InsightsService

router = APIRouter(tags=["Dashboard, Analytics & Reports"])
_service = InsightsService()


@router.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
def dashboard_summary(
    month: str | None = None,
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_dashboard_summary(
        session,
        current_user.id,
        month=month,
        currency=currency,
    )


@router.get("/api/analytics/monthly", response_model=MonthlyAnalyticsResponse)
def monthly_analytics(
    year: int = Query(default_factory=lambda: date.today().year, ge=2000, le=2100),
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_monthly_analytics(
        session,
        current_user.id,
        year=year,
        currency=currency,
    )


@router.get("/api/analytics/trends", response_model=MonthlyTrendsResponse)
def monthly_trends(
    start_month: str | None = None,
    end_month: str | None = None,
    months: int = Query(default=6, ge=1, le=60),
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_monthly_trends(
        session,
        current_user.id,
        start_month=start_month,
        end_month=end_month,
        months_count=months,
        currency=currency,
    )


@router.get("/api/analytics/categories", response_model=CategoryAnalyticsResponse)
def category_analytics(
    month: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    transaction_type: Literal["expense", "income"] = "expense",
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_category_analytics(
        session,
        current_user.id,
        month=month,
        start_date=start_date,
        end_date=end_date,
        transaction_type=transaction_type,
        currency=currency,
    )


@router.get("/api/analytics/budgets", response_model=BudgetPerformanceResponse)
def budget_performance(
    month: str | None = None,
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_budget_performance(
        session,
        current_user.id,
        month=month,
        currency=currency,
    )


@router.get("/api/analytics/comparison", response_model=IncomeExpenseComparisonResponse)
def income_expense_comparison(
    start_date: date | None = None,
    end_date: date | None = None,
    month: str | None = None,
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_income_expense_comparison(
        session,
        current_user.id,
        start_date=start_date,
        end_date=end_date,
        month=month,
        currency=currency,
    )


@router.get("/api/reports", response_model=FinancialReportResponse)
def financial_report(
    start_date: date | None = None,
    end_date: date | None = None,
    month: str | None = None,
    category: str | None = Query(default=None, max_length=80),
    transaction_type: Literal["expense", "income"] | None = None,
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_financial_report(
        session,
        current_user.id,
        start_date=start_date,
        end_date=end_date,
        month=month,
        category=category,
        transaction_type=transaction_type,
        currency=currency,
    )


@router.get("/api/reports/categories", response_model=CategoryAnalyticsResponse)
def category_report(
    month: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    transaction_type: Literal["expense", "income"] = "expense",
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_category_analytics(
        session,
        current_user.id,
        month=month,
        start_date=start_date,
        end_date=end_date,
        transaction_type=transaction_type,
        currency=currency,
    )


@router.get("/api/reports/monthly", response_model=MonthlyAnalyticsResponse)
def monthly_report(
    year: int = Query(default_factory=lambda: date.today().year, ge=2000, le=2100),
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_monthly_analytics(
        session,
        current_user.id,
        year=year,
        currency=currency,
    )


@router.get("/api/reports/export")
def export_report_csv(
    start_date: date | None = None,
    end_date: date | None = None,
    month: str | None = None,
    category: str | None = Query(default=None, max_length=80),
    transaction_type: Literal["expense", "income"] | None = None,
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    csv_body = _service.export_report_csv(
        session,
        current_user.id,
        start_date=start_date,
        end_date=end_date,
        month=month,
        category=category,
        transaction_type=transaction_type,
        currency=currency,
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="paisaflow-report.csv"',
            "X-Content-Type-Options": "nosniff",
        },
    )
