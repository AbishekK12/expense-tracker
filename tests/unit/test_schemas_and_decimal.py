"""Unit tests for Pydantic v2 schemas, Decimal precision, currency rules, and CSV safety."""

from datetime import date
from decimal import Decimal

from pydantic import ValidationError
import pytest

from backend.app.exceptions import BadRequestError, ValidationDomainError
from backend.app.schemas import (
    BudgetCreate,
    BudgetResponse,
    CategoryCreate,
    ExpenseCreate,
    ExpenseResponse,
    IncomeCreate,
)
from backend.app.services.common import (
    compute_percentage,
    parse_month,
    quantize_money,
    sanitize_csv_cell,
    validate_amount_range,
    validate_and_quantize_amount,
    validate_date_range,
)


def test_decimal_quantization_and_precision_across_minor_units() -> None:
    # 0-decimal currency (JPY)
    assert validate_and_quantize_amount(Decimal("100"), 0, "JPY") == Decimal("100")
    with pytest.raises(ValidationDomainError, match="0 decimal place"):
        validate_and_quantize_amount(Decimal("100.5"), 0, "JPY")

    # 2-decimal currency (INR)
    assert validate_and_quantize_amount(Decimal("100.5"), 2, "INR") == Decimal("100.50")
    assert validate_and_quantize_amount(Decimal("0.10") + Decimal("0.20"), 2, "INR") == Decimal("0.30")
    with pytest.raises(ValidationDomainError, match="2 decimal place"):
        validate_and_quantize_amount(Decimal("100.505"), 2, "INR")

    # 3-decimal currency (KWD)
    assert validate_and_quantize_amount(Decimal("12.345"), 3, "KWD") == Decimal("12.345")
    with pytest.raises(ValidationDomainError, match="3 decimal place"):
        validate_and_quantize_amount(Decimal("12.3456"), 3, "KWD")


def test_decimal_avoids_float_drift_in_json_serialization() -> None:
    total = quantize_money(Decimal("0.10") + Decimal("0.20"), 2)
    assert total == Decimal("0.30")
    resp = ExpenseResponse(
        id="00000000-0000-4000-8000-000000000001",
        description="Synthetic Snack",
        amount=total,
        category="Food",
        currency="INR",
        expense_date=date(2026, 12, 1),
    )
    assert resp.amount == Decimal("0.30")
    assert resp.model_dump(mode="json")["amount"] == 0.3

    budget = BudgetResponse(
        id="00000000-0000-4000-8000-000000000002",
        category="Food",
        month="2026-12",
        amount=Decimal("1000.00"),
        spent=Decimal("1250.50"),
        remaining=Decimal("0.00"),
        overspent=Decimal("250.50"),
        utilization_percent=compute_percentage(Decimal("1250.50"), Decimal("1000.00")),
        over_budget=True,
        currency="INR",
    )
    assert budget.utilization_percent == Decimal("125.05")
    assert budget.model_dump(mode="json")["overspent"] == 250.5


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"description": "   ", "amount": 10, "category": "Food", "expense_date": "2026-12-01"},
        {"description": "Lunch", "amount": 0, "category": "Food", "expense_date": "2026-12-01"},
        {"description": "Lunch", "amount": -5, "category": "Food", "expense_date": "2026-12-01"},
        {"description": "Lunch", "amount": True, "category": "Food", "expense_date": "2026-12-01"},
        {"description": "Lunch", "amount": "NaN", "category": "Food", "expense_date": "2026-12-01"},
        {"description": "Lunch", "amount": "Infinity", "category": "Food", "expense_date": "2026-12-01"},
        {"description": "Lunch", "amount": 10, "expense_date": "2026-12-01"},
        {"description": "Lunch", "amount": 10, "category": "Food", "currency": "IN", "expense_date": "2026-12-01"},
    ],
)
def test_expense_schema_rejects_invalid_inputs(bad_payload: dict) -> None:
    with pytest.raises(ValidationError):
        ExpenseCreate(**bad_payload)


def test_income_category_and_budget_schema_validation() -> None:
    inc = IncomeCreate(
        description="  Synthetic Salary  ",
        amount="25000.50",
        source="  Job ",
        currency="inr",
        income_date=date(2026, 12, 1),
    )
    assert inc.description == "Synthetic Salary"
    assert inc.source == "Job"
    assert inc.currency == "INR"
    assert inc.amount == Decimal("25000.50")

    with pytest.raises(ValidationError):
        CategoryCreate(name="Food", kind="invalid", color="#123456")

    with pytest.raises(ValidationError):
        CategoryCreate(name="Food", kind="expense", color="red")

    with pytest.raises(ValidationError):
        BudgetCreate(category="Food", month="2026-13", amount=500)


def test_date_month_amount_helpers_and_csv_sanitization() -> None:
    assert parse_month("2026-11") == date(2026, 11, 1)
    with pytest.raises(BadRequestError):
        parse_month("2026-99")

    with pytest.raises(BadRequestError):
        validate_date_range(date(2026, 12, 10), date(2026, 12, 1))

    with pytest.raises(BadRequestError):
        validate_amount_range(Decimal("500"), Decimal("100"))

    assert sanitize_csv_cell("=CMD()") == "'=CMD()"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-100") == "'-100"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell("Groceries") == "Groceries"
    assert sanitize_csv_cell(Decimal("125.50")) == "125.50"
