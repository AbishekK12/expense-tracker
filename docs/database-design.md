# PaisaFlow — Database Design

**Phase:** 1 (Database Architecture)  
**Target Engine:** Supabase PostgreSQL (`PostgreSQL >= 15`)  
**Migrations:**
- [20261213000001_initial_schema.sql](../supabase/migrations/20261213000001_initial_schema.sql)
- [20261213000002_rls_policies.sql](../supabase/migrations/20261213000002_rls_policies.sql)

---

## 1. Design Goals & Architectural Decisions

1. **Multi-User Ownership & Strict Isolation**: Every user-owned row carries `user_id` referencing `public.profiles(id)` (which is 1:1 with `auth.users(id)`), protected by PostgreSQL Row Level Security (RLS) and composite foreign keys.
2. **Unified `public.transactions` Ledger**: Expenses and income share identical core fields (`description`, `amount`, `category_name`, `transaction_date`). Unifying them with `transaction_type IN ('expense', 'income')` eliminates cross-table `UNION ALL` queries for dashboard summaries, monthly cash-flow charts, and financial reports while preserving backward compatibility for `/api/expenses` and `/api/income`.
3. **Exact Monetary Precision (`NUMERIC(18, 4)`)**: Replaces JSON `float` values with fixed-point decimal storage (`NUMERIC(18, 4)`). Python services must perform all arithmetic with `decimal.Decimal` (never `float`).
4. **Strict ISO 4217 Currency Validation (`currencies` + `currency_minor_unit()`)**:
   - `public.currencies` is the authoritative reference table for currency metadata (`code`, `name`, `symbol`, `minor_unit`, `is_active`), enforced via foreign keys on `profiles.default_currency`, `transactions.currency`, and `budgets.currency`.
   - PostgreSQL `CHECK` constraints cannot execute subqueries against other tables, so `public.currency_minor_unit(CHAR(3))` provides an `IMMUTABLE` SQL lookup matching `public.currencies` for 0-decimal (e.g., `JPY`, `KRW`), 2-decimal (e.g., `INR`, `USD`, `EUR`, `IDR`), and 3-decimal (e.g., `KWD`, `BHD`, `OMR`) minor units. Unsupported currency codes return `NULL` and are rejected—never silently defaulted to 2 decimal places.
   - **Coupling rule**: Adding or modifying a currency in `public.currencies` requires updating `public.currency_minor_unit()` in the same migration so FK validation and `CHECK` constraints stay synchronized.
5. **PostgreSQL 15+ Composite Ownership Foreign Keys**:
   - `public.categories` defines `CONSTRAINT uq_categories_id_user UNIQUE (id, user_id)`.
   - `public.transactions` and `public.budgets` enforce `FOREIGN KEY (category_id, user_id) REFERENCES public.categories (id, user_id) ON DELETE SET NULL (category_id)`.
   - Column-specific `ON DELETE SET NULL (category_id)` (introduced in PostgreSQL 15, standard on Supabase) nulls only `category_id` if a category is hard-deleted while keeping `user_id` (`NOT NULL`) intact.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    AUTH_USERS ||--|| PROFILES : "1:1 id = auth.users.id"
    CURRENCIES ||--o{ PROFILES : "default_currency"
    CURRENCIES ||--o{ TRANSACTIONS : "currency"
    CURRENCIES ||--o{ BUDGETS : "currency"
    PROFILES ||--o{ CATEGORIES : "owns (user_id)"
    PROFILES ||--o{ TRANSACTIONS : "owns (user_id)"
    PROFILES ||--o{ BUDGETS : "owns (user_id)"
    CATEGORIES ||--o{ TRANSACTIONS : "composite FK (category_id, user_id)"
    CATEGORIES ||--o{ BUDGETS : "composite FK (category_id, user_id)"

    PROFILES ||--o{ ACCOUNTS : "future: owns"
    ACCOUNTS ||--o{ TRANSACTIONS : "future: account_id"
    PROFILES ||--o{ RECURRING_TRANSACTIONS : "future: owns"
    TRANSACTIONS ||--o{ ATTACHMENTS : "future: has receipts"
```

---

## 3. Category Resolution, Rename & Archival Rules

### Disjoint-Slot Uniqueness (No Ambiguous `both` Matches)
`public.categories` enforces two partial unique indexes on active (`is_archived = FALSE`) rows:
- `uq_categories_user_name_expense_slot`: `(user_id, lower(btrim(name))) WHERE is_archived = FALSE AND kind IN ('expense', 'both')`
- `uq_categories_user_name_income_slot`: `(user_id, lower(btrim(name))) WHERE is_archived = FALSE AND kind IN ('income', 'both')`

This allows a user to have disjoint `"Interest"` (`expense`) and `"Interest"` (`income`) categories if needed, while strictly preventing `"Salary"` (`income`) and `"Salary"` (`both`) from coexisting—guaranteeing at most **one** matching active category when resolving by `(user_id, name, transaction_type)`.

### Concurrent Category Creation
- **Explicit `POST /api/categories`**: Insert normally; catch SQLSTATE `23505` (`unique_violation`) on either partial unique index and return `409 Conflict`.
- **Auto-resolution during transaction/budget writes**: Because PostgreSQL `ON CONFLICT` targets a single index, auto-create helpers should use `INSERT INTO public.categories (...) VALUES (...) ON CONFLICT DO NOTHING` followed by a `SELECT` for `(user_id, lower(btrim(name)), kind IN (target_kind, 'both'), is_archived = FALSE)` inside the same transaction (or a `SAVEPOINT` catching `unique_violation`).

### Category Rename Behavior
- Renaming `categories.name` (e.g., `"Food"` -> `"Dining Out"`) **does not mutate** `transactions.category_name` on historical transactions. Historical ledger entries preserve the label recorded at transaction time (`category_name`).
- `budgets` likewise keeps `budgets.category_name` as stored unless explicitly edited, avoiding unexpected `uq_budgets_user_cat_month_currency` collisions during category renames.
- Budget spending aggregation matches linked transactions by `category_id` (so old `"Food"` and new `"Dining Out"` expenses linked to the same `category_id` roll up together) and unlinked legacy records by normalized `category_name`:

```sql
WHERE t.user_id = b.user_id
  AND t.transaction_type = 'expense'
  AND t.currency = b.currency
  AND t.deleted_at IS NULL
  AND t.transaction_date >= b.budget_month
  AND t.transaction_date < (b.budget_month + INTERVAL '1 month')::date
  AND (
      (b.category_id IS NOT NULL AND t.category_id = b.category_id)
      OR (
          b.category_id IS NULL
          AND t.category_id IS NULL
          AND lower(btrim(t.category_name)) = lower(btrim(b.category_name))
      )
  )
```

### Category Compatibility, Kind-Change & Archival Guards
Triggers enforce consistency across `categories`, `transactions`, and `budgets`:
1. `trg_transactions_validate_category` and `trg_budgets_validate_category` (`BEFORE INSERT OR UPDATE`) acquire a `FOR SHARE` row lock on the referenced `categories` row and verify:
   - `transactions.category_id` has `kind IN (transaction_type, 'both')`.
   - `budgets.category_id` has `kind IN ('expense', 'both')`.
   - `is_archived = FALSE` whenever `category_id` is assigned on `INSERT` or changed on `UPDATE` (`NEW.category_id IS DISTINCT FROM OLD.category_id`). Existing transactions/budgets keep working if their category is archived later.
2. `trg_categories_validate_kind_change` (`BEFORE UPDATE OF kind` on `public.categories`, running as `SECURITY INVOKER`) prevents changing/narrowing `kind` if any linked `transactions` (active **or** soft-deleted) or `budgets` scoped to `NEW.user_id` would become incompatible. Paired with `FOR SHARE` in the child triggers, this prevents `READ COMMITTED` write skew without blocking concurrent transaction inserts on the same category.

---

## 4. Deletion & Archival Policy

| Table | Mechanism | Behavior |
|---|---|---|
| `profiles` | `ON DELETE CASCADE` from `auth.users` + `deleted_at` | Deleting the Supabase Auth user cascades to `profiles`, `categories`, `transactions`, and `budgets`. |
| `categories` | `is_archived BOOLEAN` (soft archive) + `ON DELETE SET NULL (category_id)` | Archived categories stay hidden from new pickers while keeping historical FKs intact; hard delete preserves `category_name` snapshots. |
| `transactions` | Soft delete (`deleted_at TIMESTAMPTZ`) | Normal API queries filter `deleted_at IS NULL`; partial indexes exclude deleted rows. |
| `budgets` | Soft delete (`deleted_at TIMESTAMPTZ`) | Normal API queries filter `deleted_at IS NULL`; unique index allows re-creating a budget for the same `(category, month, currency)` after deletion. |

---

## 5. JSON-to-PostgreSQL Migration Strategy (Not Executed Yet)

Existing JSON persistence (`data/expenses.json`, `data/income.json`, `data/categories.json`, `data/budgets.json`, and legacy root `expense.json`) remains untouched in Phase 1.

When executing data migration in a later phase:
1. **Read-Only Backup & Validation**: Read JSON files without modifying or deleting them; validate positive finite `Decimal` amounts, ISO dates, hex colors, and supported ISO 4217 currencies in a `--dry-run` pass.
2. **Deterministic IDs**: Preserve existing UUIDv4 `id` values from `data/*.json`. For legacy integer `expense_id` records in `expense.json` (if included), derive deterministic UUIDv5 values using a fixed namespace so re-runs are idempotent.
3. **Single-Transaction Load Order**:
   - Confirm target `public.profiles` row exists for the migrating `user_id`.
   - Upsert `public.categories` (`ON CONFLICT DO NOTHING` + lookup).
   - Insert `public.transactions` (`ON CONFLICT (id) DO NOTHING`), converting amounts via `Decimal(str(amount))`.
   - Insert `public.budgets` (`YYYY-MM` -> `YYYY-MM-01`, `ON CONFLICT DO NOTHING`).
4. **Reconciliation**: Compare per-type row counts and exact `Decimal` sums (`SUM(amount)`) between JSON inputs and PostgreSQL rows before switching backend repositories.

---

## 6. Rollback Strategy

Migrations are transactional (`BEGIN; ... COMMIT;`). Because `supabase/migrations/` files are forward-only in Supabase CLI:
- **Partial Rollback of RLS & Auth Sync Only (`20261213000002_rls_policies.sql`)**:
  ```sql
  BEGIN;
  DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
  DROP TRIGGER IF EXISTS on_auth_user_updated ON auth.users;
  DROP FUNCTION IF EXISTS public.handle_new_user(), public.handle_user_updated();

  DROP POLICY IF EXISTS currencies_select_authenticated ON public.currencies;
  DROP POLICY IF EXISTS profiles_select_own ON public.profiles;
  DROP POLICY IF EXISTS profiles_insert_own ON public.profiles;
  DROP POLICY IF EXISTS profiles_update_own ON public.profiles;
  DROP POLICY IF EXISTS categories_select_own ON public.categories;
  DROP POLICY IF EXISTS categories_insert_own ON public.categories;
  DROP POLICY IF EXISTS categories_update_own ON public.categories;
  DROP POLICY IF EXISTS categories_delete_own ON public.categories;
  DROP POLICY IF EXISTS transactions_select_own ON public.transactions;
  DROP POLICY IF EXISTS transactions_insert_own ON public.transactions;
  DROP POLICY IF EXISTS transactions_update_own ON public.transactions;
  DROP POLICY IF EXISTS transactions_delete_own ON public.transactions;
  DROP POLICY IF EXISTS budgets_select_own ON public.budgets;
  DROP POLICY IF EXISTS budgets_insert_own ON public.budgets;
  DROP POLICY IF EXISTS budgets_update_own ON public.budgets;
  DROP POLICY IF EXISTS budgets_delete_own ON public.budgets;

  ALTER TABLE public.currencies   DISABLE ROW LEVEL SECURITY;
  ALTER TABLE public.profiles     DISABLE ROW LEVEL SECURITY;
  ALTER TABLE public.categories   DISABLE ROW LEVEL SECURITY;
  ALTER TABLE public.transactions DISABLE ROW LEVEL SECURITY;
  ALTER TABLE public.budgets      DISABLE ROW LEVEL SECURITY;

  REVOKE ALL ON TABLE
      public.currencies, public.profiles, public.categories, public.transactions, public.budgets
  FROM authenticated;
  COMMIT;
  ```
- **Full Schema Rollback (Pre-production / Local Development)**: Run `supabase db reset` to rebuild cleanly from migrations + `supabase/seed.sql`, or run the partial rollback above followed by:
  1. `DROP TABLE IF EXISTS public.budgets, public.transactions, public.categories, public.profiles, public.currencies;`
  2. `DROP FUNCTION IF EXISTS public.validate_category_kind_change(), public.validate_transaction_category(), public.validate_budget_category(), public.set_updated_at(), public.currency_minor_unit(CHAR(3));` (Keep `pgcrypto` installed, as Supabase internal schemas may depend on it.)
- **Production Safety**: Never run destructive `DROP` statements automatically; take a `pg_dump` snapshot prior to deploying any migration and use additive forward migrations for fixes.

---

## 7. Dedicated Application Role (`app_user`) & Runtime Integration

FastAPI + SQLAlchemy connects to Supabase PostgreSQL using the restricted `app_user` role:
1. **Restricted Application Role (Never `postgres` or `service_role`)**:
   ```sql
   CREATE ROLE app_user LOGIN PASSWORD '<redacted>' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
   GRANT USAGE ON SCHEMA public TO app_user;
   GRANT authenticated TO app_user;
   ```
2. **Pooler Configuration (`backend/app/database.py`)**: `DB_POOL_MODE=auto` selects `QueuePool` for Supavisor session pooling (port `5432`) and `NullPool` with `prepare_threshold=None` for Supavisor transaction pooling (port `6543`). Runtime connections strictly reject `postgres`, `service_role`, and `supabase_admin`.
3. **Per-Transaction Identity Binding**: Inside `get_db_session()`, each request opens `session.begin()` and executes `set_config('role', 'authenticated', true)` plus `set_config('request.jwt.claim.*', ..., true)`, guaranteeing automatic reset on `COMMIT` or `ROLLBACK`.
4. **Backend Repositories (`backend/app/repositories/`)**: Every repository enforces explicit `WHERE user_id = :uid` and `deleted_at IS NULL` predicates alongside PostgreSQL RLS policies and composite ownership foreign keys (`fk_transactions_category_owner`, `fk_budgets_category_owner`).

---

## 8. Documented Optional Future Tables (Out of Phase 1 Scope)

1. **`public.accounts`**: `id (UUID PK)`, `user_id (FK -> profiles)`, `name`, `account_type ('cash'|'bank'|'credit_card'|'upi'|'wallet')`, `currency (FK -> currencies)`, `opening_balance NUMERIC(18, 4)`, `is_archived BOOLEAN`, timestamps. Future nullable `transactions.account_id`.
2. **`public.recurring_transactions`**: `id (UUID PK)`, `user_id`, `category_id`, `account_id`, `transaction_type`, `description`, `category_name`, `amount NUMERIC(18, 4)`, `currency`, `frequency ('daily'|'weekly'|'monthly'|'yearly')`, `interval_count INT`, `start_date DATE`, `end_date DATE`, `next_run_date DATE`, `is_active BOOLEAN`, timestamps.
3. **`public.attachments`**: `id (UUID PK)`, `user_id`, `transaction_id (FK -> transactions ON DELETE CASCADE)`, `storage_bucket`, `storage_path`, `file_name`, `mime_type`, `size_bytes BIGINT`, `created_at`.
