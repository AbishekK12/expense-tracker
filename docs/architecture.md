# PaisaFlow — Backend & Database Security Architecture

## 1. Current State vs. Target Architecture

- **Implemented Backend Architecture (Phase 2 + Phase 3)**:
  - Layered FastAPI backend under `backend/app/` separating `routes -> services -> repositories -> models -> schemas`.
  - Supabase Auth JWT verification (`backend/app/auth.py`) and restricted `app_user` PostgreSQL connectivity (`backend/app/database.py`) with transaction-local RLS context (`set_config(..., true)`).
  - All financial calculations in Python services use `decimal.Decimal` quantized to the currency's ISO 4217 minor unit (`0`, `2`, or `3`), eliminating floating-point drift and never combining distinct currencies into single totals.
  - Legacy CLIs ([main.py](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/main.py), [backend/src/main.py](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/backend/src/main.py)) and JSON persistence helpers ([backend/src/storage.py](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/backend/src/storage.py), [backend/src/income_storage.py](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/backend/src/income_storage.py), [backend/src/json_store.py](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/backend/src/json_store.py)) remain intact for CLI and regression compatibility.
- **Pending Frontend Migration (Phase 4)**:
  - `frontend/` remains the Phase 1 prototype until Phase 4 Vanilla HTML/CSS/JS + Supabase Auth client integration begins.

---

## 2. Backward-Compatible API Mapping

| Existing Endpoint | Target `transactions` / Table Mapping | Notes |
|---|---|---|
| `/api/expenses` | `transactions` (`transaction_type = 'expense'`, `deleted_at IS NULL`) | `category` ↔ `category_name`, `expense_date` ↔ `transaction_date` |
| `/api/income` | `transactions` (`transaction_type = 'income'`, `deleted_at IS NULL`) | `source` ↔ `category_name`, `income_date` ↔ `transaction_date` |
| `/api/categories` | `categories` (`is_archived = FALSE` by default) | Returns `kind IN (requested_kind, 'both')`; `DELETE` archives by default (`?permanent=true` hard-deletes) |
| `/api/budgets` | `budgets` (`deleted_at IS NULL`) | `month` (`YYYY-MM`) ↔ `budget_month` (`YYYY-MM-01`); `spent`, `remaining`, `overspent`, `utilization_percent` computed with `Decimal` over active expenses matching `(user_id, category, month, currency)` |
| `/api/dashboard/summary`, `/api/analytics/*`, `/api/reports`, `/api/reports/export` | `transactions` (`deleted_at IS NULL`) | Single-table indexed aggregations scoped to `user_id` and a single currency (plus separate per-currency `currency_summaries`) |

---

## 3. FastAPI JWT Verification & SQLAlchemy RLS Integration

Verifying a Supabase Auth JWT inside FastAPI **does not** automatically configure PostgreSQL RLS identity:
- Direct SQLAlchemy connections bypass PostgREST, so `auth.uid()` returns `NULL` unless transaction claims are explicitly set.
- Connecting SQLAlchemy as `postgres` or `service_role` bypasses RLS completely (`BYPASSRLS`).

### Required Request Lifecycle (Phase 2 Implementation Pattern)
1. **Verify JWT (`get_current_user`)**:
   - Require `Authorization: Bearer <token>`.
   - Verify signature via Supabase JWKS (`ES256`/`RS256`) or configured HS256 JWT secret, validating `exp`, `aud = "authenticated"`, and `iss`.
   - Extract `sub` (UUID) server-side; **never** trust `user_id` from request payloads or query parameters.
2. **Restricted Non-Bypass DB Role**:
   - Provision a dedicated role (`app_user`) with `NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`, grant `USAGE ON SCHEMA public`, and `GRANT authenticated TO app_user;` (never connect request sessions as `postgres` or `service_role`).
   - When routing through Supabase Supavisor transaction pooling (port `6543`), use SQLAlchemy `NullPool` (or matching pool limits) so Supavisor handles connection pooling without double-pooling contention.
3. **Transaction-Local Session Context (`SET LOCAL` via `set_config`)**:
   - Inside each request's explicit transaction (`with session.begin():` / `async with session.begin():`), before executing any domain query, bind claims scoped strictly to the current transaction (`is_local = true`):
     ```sql
     SELECT
         set_config('role', 'authenticated', true),
         set_config('request.jwt.claim.sub', :user_id, true),
         set_config('request.jwt.claim.role', 'authenticated', true),
         set_config('request.jwt.claims', :claims_json, true);
     ```
   - `is_local = true` guarantees claims are automatically cleared at `COMMIT` or `ROLLBACK` so pooled connections never leak identity across requests.
4. **Supabase Supavisor Transaction Pooling (Port `6543`) Compatibility**:
   - Disable driver prepared statement caching (`statement_cache_size=0` for `asyncpg`; `prepare_threshold=None` for `psycopg3`) when connecting through Supavisor in transaction pooling mode.
   - Because `set_config(..., true)` runs inside the active transaction block, it works reliably in transaction pooling mode without session-state drift.
5. **Defense-in-Depth**:
   - Repositories also explicitly filter `WHERE user_id = :current_user_id` and assign `user_id = current_user.id` server-side on writes.

---

## 4. Database Testing Plan (To Execute Against Dev PostgreSQL / Supabase)

1. **Fresh-Database Migration Smoke Test**:
   - Run `20261213000001_initial_schema.sql`, `20261213000002_rls_policies.sql`, and `supabase/seed.sql` on a clean PostgreSQL 15+ / local Supabase instance and verify zero errors.
2. **Constraint & Precision Tests**:
   - Reject `currency = 'XXX'` (unsupported ISO code) on `profiles`, `transactions`, and `budgets`.
   - Verify 0-decimal (`JPY`: `100` ok, `100.5` fails), 2-decimal (`INR`: `100.50` ok, `100.505` fails), and 3-decimal (`KWD`: `12.345` ok, `12.3456` fails).
   - Verify `budgets` currency uniqueness (`INR` and `USD` allowed for same category+month; duplicate `INR` rejected) and `budget_month` first-of-month check.
3. **Category Ownership, Kind, Archive & Concurrency Tests**:
   - Verify composite FK `fk_transactions_category_owner` / `fk_budgets_category_owner` blocks cross-user `category_id` linkage and nulls only `category_id` on category delete.
   - Verify disjoint-slot unique indexes reject `("Food", "expense")` + `("Food", "both")` while allowing `("Interest", "expense")` + `("Interest", "income")`.
   - Simulate concurrent `INSERT` of the same category and verify conflict handling (`23505` / `ON CONFLICT DO NOTHING` + lookup).
   - Verify budgets reject `'income'` categories, new transactions reject archived categories, and editing historical transactions whose category was later archived succeeds.
4. **Auth Trigger & `SECURITY DEFINER` Tests**:
   - Insert `auth.users` with `email = NULL` and verify `profiles` creation succeeds; update `auth.users.email` and verify sync.
   - Confirm `anon` and `authenticated` cannot call `handle_new_user()` or `handle_user_updated()` directly.
5. **FastAPI + SQLAlchemy + Transaction-Pooling RLS Integration Tests**:
   - Connect via SQLAlchemy using the non-bypass role and Supavisor transaction-pooling configuration (`statement_cache_size=0` / `prepare_threshold=None`), running two concurrent/sequential synthetic users (`User A`, `User B`) and `anon`:
     - Verify `anon` receives permission denied / 0 rows.
     - Verify `User A` cannot `SELECT`, `UPDATE`, or `DELETE` `User B`'s profiles, categories, transactions, or budgets.
     - Verify connection pool reuse after `User A`'s request does not leak `User A`'s `auth.uid()` into `User B`'s or an unauthenticated request's transaction.
