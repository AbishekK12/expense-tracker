# PaisaFlow — Database Data Dictionary

## Core Tables

### 1. `public.currencies`
Supported ISO 4217 currency reference table.

| Column | Type | Nullable | Default | Constraints | Description |
|---|---|---|---|---|---|
| `code` | `CHAR(3)` | No | — | `PK`, `CHECK (code ~ '^[A-Z]{3}$')` | ISO 4217 uppercase currency code (e.g., `INR`, `USD`, `JPY`, `KWD`). |
| `name` | `VARCHAR(80)` | No | — | — | Currency display name. |
| `symbol` | `VARCHAR(8)` | No | — | — | Currency symbol (e.g., `₹`, `$`, `¥`). |
| `minor_unit` | `SMALLINT` | No | — | `CHECK (minor_unit IN (0, 2, 3))` | Permitted decimal places for amounts in this currency. |
| `is_active` | `BOOLEAN` | No | `TRUE` | — | Enables/disables currency selection in UI/API. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Creation timestamp (UTC). |

---

### 2. `public.profiles`
User preferences and identity extension table, synchronized 1:1 with `auth.users`.

| Column | Type | Nullable | Default | Constraints | Description |
|---|---|---|---|---|---|
| `id` | `UUID` | No | — | `PK`, `FK -> auth.users(id) ON DELETE CASCADE` | Supabase Auth user UUID (`auth.uid()`). |
| `email` | `VARCHAR(255)` | Yes | `NULL` | — | Nullable to support phone/OTP or email-less auth providers. |
| `full_name` | `VARCHAR(120)` | No | `''` | — | User display name synced from `raw_user_meta_data`. |
| `default_currency` | `CHAR(3)` | No | `'INR'` | `FK -> public.currencies(code)`, `CHECK (currency_minor_unit(default_currency) IS NOT NULL)` | User's default currency preference. |
| `locale` | `VARCHAR(16)` | No | `'en-IN'` | — | Formatting locale identifier. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Record creation timestamp (UTC). |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | Trigger-managed | Last update timestamp (UTC). |
| `deleted_at` | `TIMESTAMPTZ` | Yes | `NULL` | — | Optional soft-deactivation timestamp. |

---

### 3. `public.categories`
User-defined classification tags for expenses, income, or both.

| Column | Type | Nullable | Default | Constraints | Description |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | `PK`, `UNIQUE (id, user_id)` | Category UUID. |
| `user_id` | `UUID` | No | — | `FK -> public.profiles(id) ON DELETE CASCADE` | Owning user UUID. |
| `name` | `VARCHAR(80)` | No | — | `CHECK (char_length(btrim(name)) > 0)` | Category name (unique per active slot). |
| `kind` | `VARCHAR(10)` | No | `'expense'` | `CHECK (kind IN ('expense', 'income', 'both'))` | Transaction type compatibility. |
| `color` | `CHAR(7)` | No | `'#64748b'` | `CHECK (color ~ '^#[0-9A-Fa-f]{6}$')` | Six-digit hex color code. |
| `is_archived` | `BOOLEAN` | No | `FALSE` | — | When `TRUE`, prevents new transaction/budget linkage. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Record creation timestamp (UTC). |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | Trigger-managed | Last update timestamp (UTC). |

**Indexes**:
- `uq_categories_user_name_expense_slot`: `UNIQUE (user_id, lower(btrim(name))) WHERE is_archived = FALSE AND kind IN ('expense', 'both')`
- `uq_categories_user_name_income_slot`: `UNIQUE (user_id, lower(btrim(name))) WHERE is_archived = FALSE AND kind IN ('income', 'both')`
- `idx_categories_user_kind`: `(user_id, kind) WHERE is_archived = FALSE`
- **Triggers**: `trg_categories_updated_at`, `trg_categories_validate_kind_change` (`BEFORE UPDATE OF kind`)

---

### 4. `public.transactions`
Unified ledger storing both expenses (`transaction_type = 'expense'`) and income (`transaction_type = 'income'`).

| Column | Type | Nullable | Default | Constraints | Description |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | `PK` | Transaction UUID. |
| `user_id` | `UUID` | No | — | `FK -> public.profiles(id) ON DELETE CASCADE` | Owning user UUID. |
| `category_id` | `UUID` | Yes | `NULL` | Composite `FK (category_id, user_id) -> categories(id, user_id) ON DELETE SET NULL (category_id)` | Optional normalized category reference. |
| `transaction_type` | `VARCHAR(10)` | No | — | `CHECK (transaction_type IN ('expense', 'income'))` | Discriminator between expense and income. |
| `description` | `VARCHAR(200)` | No | — | `CHECK (char_length(btrim(description)) > 0)` | Transaction description. |
| `category_name` | `VARCHAR(80)` | No | — | `CHECK (char_length(btrim(category_name)) > 0)` | Historical label (`category` for expenses, `source` for income). |
| `amount` | `NUMERIC(18, 4)` | No | — | `CHECK (currency_minor_unit(currency) IS NOT NULL AND amount > 0 AND amount = round(amount, currency_minor_unit(currency)))` | Exact positive monetary amount validated to currency minor unit. |
| `currency` | `CHAR(3)` | No | `'INR'` | `FK -> public.currencies(code)` | ISO 4217 currency code. |
| `transaction_date` | `DATE` | No | — | — | Effective date (`expense_date` / `income_date`). |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Record creation timestamp (UTC). |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | Trigger-managed | Last update timestamp (UTC). |
| `deleted_at` | `TIMESTAMPTZ` | Yes | `NULL` | — | Soft-delete timestamp (`NULL` = active). |

**Indexes**:
- `idx_transactions_user_type_date`: `(user_id, transaction_type, transaction_date DESC, id DESC) WHERE deleted_at IS NULL`
- `idx_transactions_user_date`: `(user_id, transaction_date DESC, id DESC) WHERE deleted_at IS NULL`
- `idx_transactions_user_cat_currency_date`: `(user_id, lower(btrim(category_name)), currency, transaction_date) WHERE deleted_at IS NULL`
- `idx_transactions_category_id`: `(category_id) WHERE category_id IS NOT NULL`

---

### 5. `public.budgets`
Monthly spending limits per user, category, month, and currency.

| Column | Type | Nullable | Default | Constraints | Description |
|---|---|---|---|---|---|
| `id` | `UUID` | No | `gen_random_uuid()` | `PK` | Budget UUID. |
| `user_id` | `UUID` | No | — | `FK -> public.profiles(id) ON DELETE CASCADE` | Owning user UUID. |
| `category_id` | `UUID` | Yes | `NULL` | Composite `FK (category_id, user_id) -> categories(id, user_id) ON DELETE SET NULL (category_id)` | Must reference `kind IN ('expense', 'both')`. |
| `category_name` | `VARCHAR(80)` | No | — | `CHECK (char_length(btrim(category_name)) > 0)` | Category name label. |
| `budget_month` | `DATE` | No | — | `CHECK (EXTRACT(DAY FROM budget_month) = 1)` | First day of target month (`YYYY-MM-01`; API renders `YYYY-MM`). |
| `amount` | `NUMERIC(18, 4)` | No | — | `CHECK (currency_minor_unit(currency) IS NOT NULL AND amount > 0 AND amount = round(amount, currency_minor_unit(currency)))` | Positive monthly spending cap. |
| `currency` | `CHAR(3)` | No | `'INR'` | `FK -> public.currencies(code)` | ISO 4217 currency code. |
| `created_at` | `TIMESTAMPTZ` | No | `now()` | — | Record creation timestamp (UTC). |
| `updated_at` | `TIMESTAMPTZ` | No | `now()` | Trigger-managed | Last update timestamp (UTC). |
| `deleted_at` | `TIMESTAMPTZ` | Yes | `NULL` | — | Soft-delete timestamp (`NULL` = active). |

**Indexes**:
- `uq_budgets_user_cat_month_currency`: `UNIQUE (user_id, lower(btrim(category_name)), budget_month, currency) WHERE deleted_at IS NULL`
- `idx_budgets_user_month`: `(user_id, budget_month) WHERE deleted_at IS NULL`
- `idx_budgets_category_id`: `(category_id) WHERE category_id IS NOT NULL`

---

## Optional Future Tables (Documented Only)

- **`public.accounts`**: `id (UUID PK)`, `user_id (UUID FK)`, `name (VARCHAR(80))`, `account_type (VARCHAR(20))`, `currency (CHAR(3))`, `opening_balance (NUMERIC(18,4))`, `is_archived (BOOLEAN)`, `created_at`, `updated_at`.
- **`public.recurring_transactions`**: `id (UUID PK)`, `user_id (UUID FK)`, `category_id (UUID FK)`, `account_id (UUID FK)`, `transaction_type (VARCHAR(10))`, `description (VARCHAR(200))`, `category_name (VARCHAR(80))`, `amount (NUMERIC(18,4))`, `currency (CHAR(3))`, `frequency (VARCHAR(16))`, `interval_count (INTEGER)`, `start_date (DATE)`, `end_date (DATE)`, `next_run_date (DATE)`, `is_active (BOOLEAN)`, `created_at`, `updated_at`.
- **`public.attachments`**: `id (UUID PK)`, `user_id (UUID FK)`, `transaction_id (UUID FK)`, `storage_bucket (VARCHAR(80))`, `storage_path (TEXT)`, `file_name (VARCHAR(255))`, `mime_type (VARCHAR(100))`, `size_bytes (BIGINT)`, `created_at (TIMESTAMPTZ)`.
