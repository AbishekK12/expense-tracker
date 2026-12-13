# PaisaFlow — API Usage Guide

All endpoints are served under `/api/*` using JSON (`Content-Type: application/json`), except CSV export (`text/csv`).

---

## 1. Authentication

### Public Endpoints
- `GET /api/health` — Returns service health and default currency metadata (`status`, `currency`, `currency_symbol`).
- `GET /api/config` — Returns default currency metadata (`currency`, `currency_symbol`).

### Protected Endpoints
All user-scoped endpoints require a verified Supabase Auth Bearer JWT:

```http
Authorization: Bearer <supabase_access_token>
```

**Validation enforced by `backend/app/auth.py`:**
- Cryptographic signature verified against Supabase JWKS (`ES256`, `RS256`, `EdDSA`) or configured symmetric `SUPABASE_JWT_SECRET` (`HS256`).
- Validates `exp`, `aud` (`authenticated`), `iss`, `role == "authenticated"`, and UUID `sub`.
- Rejects missing, expired, tampered, `anon`, and `service_role` tokens with `401 Unauthorized`.
- The authenticated user UUID is derived exclusively from verified token `sub`—client-supplied `user_id` fields are ignored.

---

## 2. Endpoint Reference

### Auth & Reference Metadata
- `GET /api/auth/me` — Returns verified `user_id`, `email`, `role`, database `db_auth_uid`, and `profile_exists`.
- `GET /api/currencies` — Lists active ISO 4217 currencies (`code`, `name`, `symbol`, `minor_unit`).

### Expenses (`/api/expenses`)
Backed by `public.transactions` (`transaction_type = 'expense'`, `deleted_at IS NULL`).

- `GET /api/expenses`
  - Query params: `search`, `category`, `category_id`, `start_date`, `end_date`, `min_amount`, `max_amount`, `currency`, `sort_by` (`date` \| `amount` \| `category` \| `description` \| `created_at`), `sort_order` (`asc` \| `desc`), `skip` (`>= 0`), `limit` (`1..200`).
- `POST /api/expenses` (returns `201 Created`)
- `GET /api/expenses/{expense_id}`
- `PUT /api/expenses/{expense_id}`
- `DELETE /api/expenses/{expense_id}` (soft delete via `deleted_at`; returns `204 No Content`)

Example synthetic request:
```json
{
  "description": "Synthetic Groceries",
  "amount": 1200.50,
  "category": "Food",
  "currency": "INR",
  "expense_date": "2026-11-05"
}
```

Example response:
```json
{
  "id": "00000000-0000-4000-8000-000000000201",
  "description": "Synthetic Groceries",
  "amount": 1200.5,
  "category": "Food",
  "category_id": "00000000-0000-4000-8000-000000000301",
  "currency": "INR",
  "expense_date": "2026-11-05",
  "created_at": "2026-11-05T10:00:00Z",
  "updated_at": "2026-11-05T10:00:00Z"
}
```

### Income (`/api/income`)
Backed by `public.transactions` (`transaction_type = 'income'`, `deleted_at IS NULL`).

- `GET /api/income` — Query params: `search`, `source`, `category_id`, `start_date`, `end_date`, `min_amount`, `max_amount`, `currency`, `sort_by`, `sort_order`, `skip`, `limit`.
- `POST /api/income` (`201 Created`)
- `GET /api/income/{income_id}`
- `PUT /api/income/{income_id}`
- `DELETE /api/income/{income_id}` (soft delete; `204 No Content`)

Example synthetic request:
```json
{
  "description": "Synthetic Monthly Salary",
  "amount": 50000.00,
  "source": "Job",
  "currency": "INR",
  "income_date": "2026-11-01"
}
```

### Categories (`/api/categories`)
- `GET /api/categories` — Query params: `kind` (`expense` \| `income` \| `both`), `include_archived` (`false` default), `search`.
- `POST /api/categories` (`201 Created`, `409 Conflict` on duplicate active slot).
- `GET /api/categories/{category_id}`
- `PUT /api/categories/{category_id}` (`409` on duplicate slot, `422` if narrowing `kind` conflicts with linked records).
- `DELETE /api/categories/{category_id}` — Soft-archives (`is_archived = true`) by default (`204 No Content`). Pass `?permanent=true` for hard deletion (`ON DELETE SET NULL (category_id)` preserves historical snapshots).

### Budgets (`/api/budgets`)
- `GET /api/budgets` — Query params: `month` (`YYYY-MM`), `category`, `currency`, `over_budget` (`true` \| `false`), `skip`, `limit`.
- `POST /api/budgets` (`201 Created`, `409 Conflict` on duplicate `(category, month, currency)`).
- `GET /api/budgets/{budget_id}`
- `PUT /api/budgets/{budget_id}`
- `DELETE /api/budgets/{budget_id}` (soft delete; `204 No Content`)

All monetary fields (`amount`, `spent`, `remaining`, `overspent`, `utilization_percent`) are computed in `Decimal` quantized to the currency's minor unit (`0`, `2`, or `3`).

Example response:
```json
{
  "id": "00000000-0000-4000-8000-000000000401",
  "category": "Food",
  "category_id": "00000000-0000-4000-8000-000000000301",
  "month": "2026-11",
  "amount": 2000.0,
  "spent": 1200.5,
  "remaining": 799.5,
  "overspent": 0.0,
  "utilization_percent": 60.03,
  "over_budget": false,
  "currency": "INR"
}
```

### Dashboard, Analytics, Reports & CSV Export
All aggregation endpoints scope primary totals to a single currency (`currency` query param or user's `default_currency`) and never combine different currencies into misleading totals. Separate per-currency totals are included in `currency_summaries`.

- `GET /api/dashboard/summary?month=YYYY-MM&currency=INR`
- `GET /api/analytics/monthly?year=2026&currency=INR`
- `GET /api/analytics/trends?start_month=YYYY-MM&end_month=YYYY-MM&months=6&currency=INR`
- `GET /api/analytics/categories?month=YYYY-MM&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&transaction_type=expense&currency=INR`
- `GET /api/analytics/budgets?month=YYYY-MM&currency=INR`
- `GET /api/analytics/comparison?month=YYYY-MM&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&currency=INR`
- `GET /api/reports?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&month=YYYY-MM&category=Food&transaction_type=expense&currency=INR`
- `GET /api/reports/categories?...`
- `GET /api/reports/monthly?year=2026&currency=INR`
- `GET /api/reports/export?...` — Returns `text/csv; charset=utf-8` (`Content-Disposition: attachment; filename="paisaflow-report.csv"`) with spreadsheet formula-injection sanitization.

---

## 3. Standard Error Responses

| Status | Meaning |
|---|---|
| `400 Bad Request` | Invalid query semantics (e.g. `start_date > end_date`, `min_amount > max_amount`, invalid `YYYY-MM`). |
| `401 Unauthorized` | Missing, expired, tampered, or non-`authenticated` JWT. |
| `404 Not Found` | Resource missing or owned by another user. |
| `409 Conflict` | Duplicate active category slot or duplicate `(category, month, currency)` budget. |
| `422 Unprocessable Entity` | Schema validation error, unsupported currency, minor-unit precision overflow, or incompatible/archived category reference. |
| `500 Internal Server Error` | Sanitized database/unexpected error (`{"detail": "A database error occurred."}`). |
