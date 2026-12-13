"""Backward-compatible API resource contract tests using synthetic auth and store."""

from fastapi.testclient import TestClient
import pytest

from backend.app.main import app
from tests.conftest import (
    SYNTHETIC_HS256_SECRET,
    SYNTHETIC_USER_A_EMAIL,
    SYNTHETIC_USER_A_ID,
    build_synthetic_jwt,
)
from tests.in_memory_store import mount_in_memory_backend


@pytest.fixture
def client(monkeypatch):
    db = mount_in_memory_backend(monkeypatch, app)
    db.ensure_profile(SYNTHETIC_USER_A_ID, SYNTHETIC_USER_A_EMAIL)
    token = build_synthetic_jwt(
        key=SYNTHETIC_HS256_SECRET,
        algorithm="HS256",
        sub=str(SYNTHETIC_USER_A_ID),
        email=SYNTHETIC_USER_A_EMAIL,
    )
    test_client = TestClient(app)
    test_client.headers.update({"Authorization": f"Bearer {token}"})
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()


def test_category_create_and_duplicate_rejected(client):
    payload = {"name": "Food", "kind": "expense", "color": "#123456"}
    created = client.post("/api/categories", json=payload)
    assert created.status_code == 201
    assert client.get("/api/categories").json()["total"] == 1
    assert client.post("/api/categories", json=payload).status_code == 409


def test_budget_calculates_spend_from_expenses(client):
    expense = client.post(
        "/api/expenses",
        json={
            "description": "Groceries",
            "amount": 1200,
            "category": "Food",
            "expense_date": "2026-11-01",
        },
    )
    assert expense.status_code == 201
    budget = client.post(
        "/api/budgets",
        json={"category": "Food", "month": "2026-11", "amount": 2000},
    )
    assert budget.status_code == 201
    assert budget.json()["spent"] == 1200
    assert budget.json()["remaining"] == 800


def test_dashboard_combines_income_and_expenses(client):
    client.post(
        "/api/expenses",
        json={
            "description": "Groceries",
            "amount": 1200,
            "category": "Food",
            "expense_date": "2026-11-01",
        },
    )
    client.post(
        "/api/income",
        json={
            "description": "Salary",
            "amount": 35000,
            "source": "Job",
            "income_date": "2026-11-01",
        },
    )
    response = client.get("/api/dashboard/summary?month=2026-11")
    assert response.status_code == 200
    assert response.json()["balance"] == 33800


def test_reports_and_analytics_return_data(client):
    client.post(
        "/api/expenses",
        json={
            "description": "Groceries",
            "amount": 1200,
            "category": "Food",
            "expense_date": "2026-11-01",
        },
    )
    client.post(
        "/api/income",
        json={
            "description": "Salary",
            "amount": 35000,
            "source": "Job",
            "income_date": "2026-11-01",
        },
    )
    assert client.get("/api/analytics/monthly?year=2026").status_code == 200
    assert (
        client.get("/api/analytics/categories?month=2026-11").json()["items"][0]["category"]
        == "Food"
    )
    assert client.get("/api/reports").json()["net_balance"] == 33800
