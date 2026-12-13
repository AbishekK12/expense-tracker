"""Comprehensive Phase 3 API, auth, isolation, Decimal/currency, and CSV export tests."""

import csv
import io
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import OperationalError

from backend.app.database import get_db_session
from backend.app.main import app
from tests.conftest import (
    SYNTHETIC_HS256_SECRET,
    SYNTHETIC_USER_A_EMAIL,
    SYNTHETIC_USER_A_ID,
    SYNTHETIC_USER_B_EMAIL,
    SYNTHETIC_USER_B_ID,
    build_synthetic_jwt,
)
from tests.in_memory_store import mount_in_memory_backend


@pytest.fixture
def api_env(monkeypatch):
    db = mount_in_memory_backend(monkeypatch, app)
    db.ensure_profile(SYNTHETIC_USER_A_ID, SYNTHETIC_USER_A_EMAIL)
    db.ensure_profile(SYNTHETIC_USER_B_ID, SYNTHETIC_USER_B_EMAIL)

    token_a = build_synthetic_jwt(
        key=SYNTHETIC_HS256_SECRET,
        algorithm="HS256",
        sub=str(SYNTHETIC_USER_A_ID),
        email=SYNTHETIC_USER_A_EMAIL,
    )
    token_b = build_synthetic_jwt(
        key=SYNTHETIC_HS256_SECRET,
        algorithm="HS256",
        sub=str(SYNTHETIC_USER_B_ID),
        email=SYNTHETIC_USER_B_EMAIL,
    )

    client = TestClient(app)
    try:
        yield client, {"Authorization": f"Bearer {token_a}"}, {"Authorization": f"Bearer {token_b}"}, db
    finally:
        app.dependency_overrides.clear()


def test_public_endpoints_and_protected_auth_enforcement(api_env) -> None:
    client, headers_a, _, _ = api_env

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/config").status_code == 200

    protected_gets = [
        "/api/expenses",
        "/api/income",
        "/api/categories",
        "/api/budgets",
        "/api/dashboard/summary",
        "/api/analytics/monthly?year=2026",
        "/api/analytics/trends",
        "/api/analytics/categories",
        "/api/analytics/budgets",
        "/api/analytics/comparison",
        "/api/reports",
        "/api/reports/categories",
        "/api/reports/monthly",
        "/api/reports/export",
    ]
    for path in protected_gets:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    anon_token = build_synthetic_jwt(key=SYNTHETIC_HS256_SECRET, algorithm="HS256", role="anon")
    service_token = build_synthetic_jwt(key=SYNTHETIC_HS256_SECRET, algorithm="HS256", role="service_role")
    assert client.get("/api/expenses", headers={"Authorization": f"Bearer {anon_token}"}).status_code == 401
    assert client.get("/api/expenses", headers={"Authorization": f"Bearer {service_token}"}).status_code == 401
    assert client.get("/api/expenses", headers=headers_a).status_code == 200


def test_expense_crud_search_filters_sorting_and_pagination(api_env) -> None:
    client, headers_a, _, _ = api_env

    # Create synthetic expenses (includes client-supplied user_id which must be ignored)
    e1 = client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "user_id": str(SYNTHETIC_USER_B_ID),
            "description": "Synthetic Groceries Alpha",
            "amount": 1200.50,
            "category": "Food",
            "expense_date": "2026-11-05",
        },
    )
    assert e1.status_code == 201
    e1_id = e1.json()["id"]

    e2 = client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Synthetic Metro Pass",
            "amount": 350.00,
            "category": "Travel",
            "expense_date": "2026-11-10",
        },
    )
    assert e2.status_code == 201

    e3 = client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Synthetic Coffee",
            "amount": 150.25,
            "category": "Food",
            "expense_date": "2026-11-12",
        },
    )
    assert e3.status_code == 201

    # Get by ID
    fetched = client.get(f"/api/expenses/{e1_id}", headers=headers_a)
    assert fetched.status_code == 200
    assert fetched.json()["description"] == "Synthetic Groceries Alpha"

    # Search, category, date, and amount range filters
    by_search = client.get("/api/expenses?search=groceries", headers=headers_a).json()
    assert by_search["total"] == 1
    assert by_search["items"][0]["id"] == e1_id

    by_amount = client.get("/api/expenses?min_amount=200&max_amount=1000", headers=headers_a).json()
    assert by_amount["total"] == 1
    assert by_amount["items"][0]["category"] == "Travel"

    by_cat_sort = client.get(
        "/api/expenses?category=food&sort_by=amount&sort_order=asc&skip=0&limit=1",
        headers=headers_a,
    ).json()
    assert by_cat_sort["total"] == 2
    assert by_cat_sort["has_more"] is True
    assert by_cat_sort["items"][0]["amount"] == 150.25

    # Update expense
    updated = client.put(
        f"/api/expenses/{e1_id}",
        headers=headers_a,
        json={
            "description": "Synthetic Groceries Updated",
            "amount": 1250.75,
            "category": "Food",
            "expense_date": "2026-11-06",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["amount"] == 1250.75

    # Soft delete expense
    assert client.delete(f"/api/expenses/{e1_id}", headers=headers_a).status_code == 204
    assert client.get(f"/api/expenses/{e1_id}", headers=headers_a).status_code == 404
    assert client.get("/api/expenses", headers=headers_a).json()["total"] == 2


def test_income_crud_search_filters_sorting_and_pagination(api_env) -> None:
    client, headers_a, _, _ = api_env

    i1 = client.post(
        "/api/income",
        headers=headers_a,
        json={
            "description": "Synthetic Monthly Salary",
            "amount": 50000.00,
            "source": "Job",
            "income_date": "2026-11-01",
        },
    )
    assert i1.status_code == 201
    i1_id = i1.json()["id"]

    i2 = client.post(
        "/api/income",
        headers=headers_a,
        json={
            "description": "Synthetic Consulting",
            "amount": 12000.50,
            "source": "Freelance",
            "income_date": "2026-11-15",
        },
    )
    assert i2.status_code == 201

    assert client.get(f"/api/income/{i1_id}", headers=headers_a).status_code == 200

    filtered = client.get(
        "/api/income?source=freelance&min_amount=10000&sort_by=amount&sort_order=desc",
        headers=headers_a,
    ).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["source"] == "Freelance"

    upd = client.put(
        f"/api/income/{i1_id}",
        headers=headers_a,
        json={
            "description": "Synthetic Revised Salary",
            "amount": 52000.00,
            "source": "Job",
            "income_date": "2026-11-01",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["amount"] == 52000

    assert client.delete(f"/api/income/{i1_id}", headers=headers_a).status_code == 204
    assert client.get(f"/api/income/{i1_id}", headers=headers_a).status_code == 404


def test_category_management_archival_kind_guards_and_disjoint_slots(api_env) -> None:
    client, headers_a, _, _ = api_env

    c_exp = client.post(
        "/api/categories",
        headers=headers_a,
        json={"name": "Interest", "kind": "expense", "color": "#112233"},
    )
    assert c_exp.status_code == 201
    cat_exp_id = c_exp.json()["id"]

    # Disjoint slot allows same name with income kind
    c_inc = client.post(
        "/api/categories",
        headers=headers_a,
        json={"name": "Interest", "kind": "income", "color": "#223344"},
    )
    assert c_inc.status_code == 201

    # Duplicate active slot or 'both' slot conflict rejected
    assert (
        client.post(
            "/api/categories",
            headers=headers_a,
            json={"name": "Interest", "kind": "both", "color": "#334455"},
        ).status_code
        == 409
    )

    # Filter by kind
    exp_cats = client.get("/api/categories?kind=expense", headers=headers_a).json()
    assert [c["kind"] for c in exp_cats["items"]] == ["expense"]

    # Create a 'both' category, link an expense, and verify kind narrowing to 'income' is blocked (422)
    c_both = client.post(
        "/api/categories",
        headers=headers_a,
        json={"name": "Travel", "kind": "both", "color": "#445566"},
    )
    assert c_both.status_code == 201
    cat_both_id = c_both.json()["id"]

    tx = client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Synthetic Train Ticket",
            "amount": 100,
            "category": "Travel",
            "category_id": cat_both_id,
            "expense_date": "2026-11-10",
        },
    )
    assert tx.status_code == 201

    narrow_resp = client.put(
        f"/api/categories/{cat_both_id}",
        headers=headers_a,
        json={"name": "Travel", "kind": "income", "color": "#445566"},
    )
    assert narrow_resp.status_code == 422

    # Archive 'Interest' (expense) via DELETE: hides category from active list
    assert client.delete(f"/api/categories/{cat_exp_id}", headers=headers_a).status_code == 204
    active_list = client.get("/api/categories?kind=expense", headers=headers_a).json()
    assert [c["name"] for c in active_list["items"]] == ["Travel"]
    archived_list = client.get(
        "/api/categories?kind=expense&include_archived=true", headers=headers_a
    ).json()
    assert len(archived_list["items"]) == 2

    # Archived category cannot be assigned to a new expense by category_id
    blocked_tx = client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Should Fail",
            "amount": 50,
            "category": "Interest",
            "category_id": cat_exp_id,
            "expense_date": "2026-11-11",
        },
    )
    assert blocked_tx.status_code == 422


def test_budget_utilization_overspending_soft_delete_and_filters(api_env) -> None:
    client, headers_a, _, _ = api_env

    # Income-only category rejected for budget
    inc_cat = client.post(
        "/api/categories",
        headers=headers_a,
        json={"name": "Bonus", "kind": "income", "color": "#18b889"},
    ).json()
    bad_budget = client.post(
        "/api/budgets",
        headers=headers_a,
        json={
            "category": "Bonus",
            "category_id": inc_cat["id"],
            "month": "2026-11",
            "amount": 1000,
        },
    )
    assert bad_budget.status_code == 422

    # Create expenses summing to 1250.55
    client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Synthetic Lunch",
            "amount": 750.25,
            "category": "Dining",
            "expense_date": "2026-11-03",
        },
    )
    client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Synthetic Dinner",
            "amount": 500.30,
            "category": "Dining",
            "expense_date": "2026-11-14",
        },
    )

    budget = client.post(
        "/api/budgets",
        headers=headers_a,
        json={"category": "Dining", "month": "2026-11", "amount": 1000},
    )
    assert budget.status_code == 201
    b_data = budget.json()
    assert b_data["spent"] == 1250.55
    assert b_data["remaining"] == 0
    assert b_data["overspent"] == 250.55
    assert b_data["utilization_percent"] == 125.06
    assert b_data["over_budget"] is True

    # Get by ID and filter over_budget=true
    assert client.get(f"/api/budgets/{b_data['id']}", headers=headers_a).status_code == 200
    assert client.get("/api/budgets?month=2026-11&over_budget=true", headers=headers_a).json()["total"] == 1
    assert client.get("/api/budgets?month=2026-11&over_budget=false", headers=headers_a).json()["total"] == 0

    # Duplicate active budget rejected with 409; soft-deleting lets us recreate it
    assert (
        client.post(
            "/api/budgets",
            headers=headers_a,
            json={"category": "Dining", "month": "2026-11", "amount": 1500},
        ).status_code
        == 409
    )
    assert client.delete(f"/api/budgets/{b_data['id']}", headers=headers_a).status_code == 204
    recreated = client.post(
        "/api/budgets",
        headers=headers_a,
        json={"category": "Dining", "month": "2026-11", "amount": 1500},
    )
    assert recreated.status_code == 201
    assert recreated.json()["remaining"] == 249.45
    assert recreated.json()["overspent"] == 0
    assert recreated.json()["over_budget"] is False


def test_dashboard_analytics_reports_and_csv_export_with_currency_isolation(api_env) -> None:
    client, headers_a, _, _ = api_env

    # INR transactions
    client.post(
        "/api/income",
        headers=headers_a,
        json={
            "description": "Synthetic Salary",
            "amount": 10000.50,
            "source": "Job",
            "currency": "INR",
            "income_date": "2026-11-01",
        },
    )
    client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "=SUM(1+1) Injection Test",
            "amount": 2500.25,
            "category": "Food",
            "currency": "INR",
            "expense_date": "2026-11-05",
        },
    )
    # USD transaction (must NEVER be mixed into INR totals!)
    client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Synthetic Cloud Hosting",
            "amount": 50.00,
            "category": "Software",
            "currency": "USD",
            "expense_date": "2026-11-06",
        },
    )
    # JPY 0-decimal validation check
    bad_jpy = client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Synthetic Yen",
            "amount": 100.5,
            "category": "Travel",
            "currency": "JPY",
            "expense_date": "2026-11-06",
        },
    )
    assert bad_jpy.status_code == 422

    # Budget in INR
    client.post(
        "/api/budgets",
        headers=headers_a,
        json={"category": "Food", "month": "2026-11", "amount": 5000, "currency": "INR"},
    )

    dash = client.get("/api/dashboard/summary?month=2026-11", headers=headers_a).json()
    assert dash["currency"] == "INR"
    assert dash["income"] == 10000.5
    assert dash["expenses"] == 2500.25
    assert dash["balance"] == 7500.25
    assert dash["budget_summary"]["total_budgeted"] == 5000
    assert dash["budget_summary"]["total_spent"] == 2500.25
    assert {c["currency"] for c in dash["currency_summaries"]} == {"INR", "USD"}

    # Query USD dashboard separately
    dash_usd = client.get("/api/dashboard/summary?month=2026-11&currency=USD", headers=headers_a).json()
    assert dash_usd["currency"] == "USD"
    assert dash_usd["expenses"] == 50.0

    # Analytics endpoints
    trends = client.get(
        "/api/analytics/trends?start_month=2026-10&end_month=2026-11", headers=headers_a
    )
    assert trends.status_code == 200
    assert len(trends.json()["items"]) == 2
    assert trends.json()["items"][1]["balance"] == 7500.25

    b_perf = client.get("/api/analytics/budgets?month=2026-11", headers=headers_a).json()
    assert b_perf["summary"]["utilization_percent"] == 50.01

    comp = client.get("/api/analytics/comparison?month=2026-11", headers=headers_a).json()
    assert comp["net_balance"] == 7500.25

    # Reports & CSV Export
    cat_rep = client.get("/api/reports/categories?month=2026-11", headers=headers_a)
    assert cat_rep.status_code == 200
    assert cat_rep.json()["items"][0]["category"] == "Food"

    mon_rep = client.get("/api/reports/monthly?year=2026", headers=headers_a)
    assert mon_rep.status_code == 200
    assert mon_rep.json()["net_balance"] == 7500.25

    csv_resp = client.get("/api/reports/export?month=2026-11", headers=headers_a)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    rows = list(csv.reader(io.StringIO(csv_resp.text)))
    assert rows[0] == ["Type", "ID", "Description", "Category/Source", "Currency", "Date", "Amount"]
    assert len(rows) == 3  # header + 1 income + 1 INR expense (USD excluded!)
    descriptions = {r[2] for r in rows[1:]}
    assert "'=SUM(1+1) Injection Test" in descriptions


def test_cross_user_isolation_across_all_endpoints(api_env) -> None:
    client, headers_a, headers_b, _ = api_env

    # User B creates private category, expense, income, and budget
    cat_b = client.post(
        "/api/categories",
        headers=headers_b,
        json={"name": "UserBPrivate", "kind": "expense", "color": "#abcdef"},
    ).json()
    exp_b = client.post(
        "/api/expenses",
        headers=headers_b,
        json={
            "description": "UserB Secret Expense",
            "amount": 999.99,
            "category": "UserBPrivate",
            "category_id": cat_b["id"],
            "expense_date": "2026-11-10",
        },
    ).json()
    inc_b = client.post(
        "/api/income",
        headers=headers_b,
        json={
            "description": "UserB Secret Income",
            "amount": 8888.00,
            "source": "UserBSource",
            "income_date": "2026-11-10",
        },
    ).json()
    bud_b = client.post(
        "/api/budgets",
        headers=headers_b,
        json={"category": "UserBPrivate", "month": "2026-11", "amount": 2000},
    ).json()

    # User A sees 0 records in lists, dashboard, analytics, reports, and CSV export
    assert client.get("/api/expenses", headers=headers_a).json()["total"] == 0
    assert client.get("/api/income", headers=headers_a).json()["total"] == 0
    assert client.get("/api/categories", headers=headers_a).json()["total"] == 0
    assert client.get("/api/budgets", headers=headers_a).json()["total"] == 0
    assert client.get("/api/dashboard/summary?month=2026-11", headers=headers_a).json()["transaction_count"] == 0
    assert client.get("/api/reports", headers=headers_a).json()["expense_count"] == 0
    assert "UserB" not in client.get("/api/reports/export", headers=headers_a).text

    # User A cannot read, update, or delete User B's resources
    assert client.get(f"/api/expenses/{exp_b['id']}", headers=headers_a).status_code == 404
    assert client.put(
        f"/api/expenses/{exp_b['id']}",
        headers=headers_a,
        json={"description": "Hijack", "amount": 1, "category": "Food", "expense_date": "2026-11-10"},
    ).status_code == 404
    assert client.delete(f"/api/expenses/{exp_b['id']}", headers=headers_a).status_code == 404

    assert client.get(f"/api/income/{inc_b['id']}", headers=headers_a).status_code == 404
    assert client.delete(f"/api/income/{inc_b['id']}", headers=headers_a).status_code == 404

    assert client.get(f"/api/categories/{cat_b['id']}", headers=headers_a).status_code == 404
    assert client.delete(f"/api/categories/{cat_b['id']}", headers=headers_a).status_code == 404

    assert client.get(f"/api/budgets/{bud_b['id']}", headers=headers_a).status_code == 404
    assert client.delete(f"/api/budgets/{bud_b['id']}", headers=headers_a).status_code == 404

    # User A cannot create records referencing User B's category_id
    cross_exp = client.post(
        "/api/expenses",
        headers=headers_a,
        json={
            "description": "Cross Cat",
            "amount": 100,
            "category": "UserBPrivate",
            "category_id": cat_b["id"],
            "expense_date": "2026-11-10",
        },
    )
    assert cross_exp.status_code == 422

    cross_bud = client.post(
        "/api/budgets",
        headers=headers_a,
        json={
            "category": "UserBPrivate",
            "category_id": cat_b["id"],
            "month": "2026-11",
            "amount": 500,
        },
    )
    assert cross_bud.status_code == 422


def test_error_handling_sanitizes_database_exceptions(api_env) -> None:
    client, headers_a, _, _ = api_env

    # Invalid date/amount/UUID bounds
    assert client.get("/api/expenses?start_date=2026-12-10&end_date=2026-12-01", headers=headers_a).status_code == 400
    assert client.get("/api/expenses?min_amount=500&max_amount=100", headers=headers_a).status_code == 400
    assert client.get("/api/dashboard/summary?month=bad-month", headers=headers_a).status_code == 400
    assert client.get(f"/api/expenses/not-a-uuid", headers=headers_a).status_code == 422
    assert client.get(f"/api/expenses/{uuid4()}", headers=headers_a).status_code == 404

    # Unexpected SQLAlchemyError returns sanitized 500 without leaking DSN/SQL
    def _broken_session():
        raise OperationalError(
            "SELECT 1",
            {},
            Exception("postgresql+psycopg://app_user:secret_pw@db.example:5432/postgres"),
        )

    app.dependency_overrides[get_db_session] = _broken_session
    safe_client = TestClient(app, raise_server_exceptions=False)
    resp = safe_client.get("/api/currencies", headers=headers_a)
    assert resp.status_code == 500
    assert resp.json() == {"detail": "A database error occurred."}
    assert "secret_pw" not in resp.text
