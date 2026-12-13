# PaisaFlow — Project Structure & Architecture Specification

**Status:** Phase 2, Phase 3 & Phase 4 Complete (Phase 5 E2E Testing & Deployment Pending)  
**Target Stack:** Vanilla HTML5 / CSS3 / JavaScript · Python FastAPI · Supabase PostgreSQL · SQLAlchemy 2.x · `psycopg` 3 · Supabase Auth (`PyJWT`) · `pytest`

---

## 1. Project Overview

**PaisaFlow** is a multi-user personal finance and expense tracking application designed to track expenses, income, categories, monthly budgets, cash-flow analytics, and financial reports with strict per-user data isolation.

### Architectural Transition Summary
- **Existing State (Phase 1 Complete for Database DDL/RLS)**:
  - A working single-user prototype exists: FastAPI routes in `backend/app/routes/` read and write local JSON files (`data/*.json`) via `src/`, while legacy CLI tools (`main.py`, `src/main.py`) also operate on local JSON files.
  - A React + TypeScript + Vite prototype currently exists inside `frontend/`.
  - The production-grade **Supabase PostgreSQL** schema (`currencies`, `profiles`, `categories`, `transactions`, `budgets`), constraints, triggers, Row Level Security (RLS) policies, and least-privilege `authenticated` grants are deployed and verified on the dev database (`supabase/migrations/20261213000001` through `000003`).
- **Target State (Phases 2–5)**:
  - **Frontend**: Vanilla HTML5, CSS3, and modular ES6+ JavaScript (no React, Angular, Vue, or other frontend framework), preserving all existing UI features and responsive behavior while integrating Supabase Auth.
  - **Backend**: Layered Python FastAPI architecture (`routes -> services -> repositories -> models -> schemas`) backed by SQLAlchemy + `psycopg` connecting as a restricted, non-bypass PostgreSQL role (`app_user`).
  - **Authentication & Isolation**: Supabase Auth issues JWTs; FastAPI verifies every Bearer token and binds transaction-local PostgreSQL claims (`set_config(..., true)`) so PostgreSQL RLS enforces user isolation alongside explicit repository `user_id` filters.

---

## 2. Current Project Structure (As Inspected)

The directory tree below reflects the **exact files currently present** in the repository (excluding tool caches `.git/`, `.venv/`, `.pytest_cache/`, `frontend/node_modules/`, and `__pycache__/`):

```text
expense-tracker-main/
│
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── budgets.py
│   │   │   ├── categories.py
│   │   │   ├── expenses.py
│   │   │   ├── income.py
│   │   │   └── insights.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── budget.py
│   │   │   ├── category.py
│   │   │   ├── expense.py
│   │   │   └── income.py
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── database.py
│   │   └── main.py
│   ├── __init__.py
│   ├── .env
│   └── .env.example
│
├── docs/
│   ├── architecture.md
│   ├── data-dictionary.md
│   ├── database-design.md
│   └── migration-execution-report.md
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── api.ts
│   │   ├── main.tsx
│   │   └── style.css
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── src/
│   ├── __init__.py
│   ├── expense.py
│   ├── income.py
│   ├── income_storage.py
│   ├── json_store.py
│   ├── main.py
│   ├── storage.py
│   └── utils.py
│
├── supabase/
│   ├── migrations/
│   │   ├── 20261213000001_initial_schema.sql
│   │   ├── 20261213000002_rls_policies.sql
│   │   └── 20261213000003_revoke_excess_authenticated_grants.sql
│   └── seed.sql
│
├── tests/
│   ├── test_api_resources.py
│   ├── test_calculate_total.py
│   ├── test_category_summary.py
│   ├── test_db_connection.py
│   ├── test_expense.py
│   ├── test_income.py
│   ├── test_storage.py
│   └── test_validation.py
│
├── tracker/
│   ├── __init__.py
│   ├── add_expense.py
│   ├── calculate_total.py
│   ├── category_sum.py
│   ├── delete_expense.py
│   ├── expense.py
│   ├── storage.py
│   ├── validation.py
│   └── view_expenses.py
│
├── .env
├── .gitignore
├── AGENTS.md
├── main.py
├── README.md
└── requirements.txt
```

### Existing Implementation vs. Remaining Work
- **Implemented & Active (Backend Phase 1–3)**:
  - `supabase/migrations/` (`000001`, `000002`, `000003`): PostgreSQL schema, triggers, RLS policies, and least-privilege `authenticated` grants.
  - `backend/app/config.py`, `auth.py`, `database.py`, `exceptions.py`, `main.py`: Configuration, Supabase JWT verification, restricted `app_user` engine/pooling, transaction-local `set_config` RLS binding, and sanitized error handling.
  - `backend/app/models/`: SQLAlchemy 2.x ORM models (`Currency`, `Profile`, `Category`, `Transaction`, `Budget`).
  - `backend/app/repositories/`: SQLAlchemy repositories with explicit `user_id` ownership and `deleted_at IS NULL` filters plus SQLSTATE mapping.
  - `backend/app/services/` & `schemas/` & `routes/`: Full `Decimal`-precision business logic and authenticated REST endpoints for `/api/expenses`, `/api/income`, `/api/categories`, `/api/budgets`, `/api/dashboard/summary`, `/api/analytics/*`, `/api/reports`, `/api/reports/export`, and `/api/currencies`.
  - `backend/src/` & `tracker/` & `main.py`: Local JSON persistence and CLI applications preserved intact.
- **Remaining Work (Phases 4–5)**:
  - Migration of `frontend/` from the current React/TS/Vite prototype to Vanilla HTML5, CSS3, and JavaScript with Supabase Auth integration (Phase 4).
  - End-to-end Playwright UI tests and live multi-user DB write integration runs where `TEST_ADMIN_DATABASE_URL` is provisioned (Phase 5).

---

## 3. Proposed Future Project Structure

The finalized target layout preserves existing backend/database foundations, organizes tests into `unit/` and `integration/`, and aligns `frontend/` with the target Vanilla HTML/CSS/JavaScript stack:

```text
PaisaFlow/
│
├── frontend/
│   ├── assets/
│   │   └── favicon.svg
│   ├── css/
│   │   ├── tokens.css
│   │   ├── layout.css
│   │   ├── components.css
│   │   └── responsive.css
│   ├── js/
│   │   ├── api.js
│   │   ├── auth.js
│   │   ├── state.js
│   │   ├── formatters.js
│   │   ├── csv.js
│   │   ├── charts.js
│   │   └── app.js
│   ├── components/
│   │   ├── sidebar.js
│   │   ├── topbar.js
│   │   ├── modal.js
│   │   ├── tables.js
│   │   └── alerts.js
│   ├── pages/
│   │   ├── overview.js
│   │   ├── transactions.js
│   │   ├── income.js
│   │   ├── categories.js
│   │   ├── budgets.js
│   │   ├── analytics.js
│   │   ├── reports.js
│   │   └── auth.js
│   ├── .env.example
│   └── index.html
│
├── backend/
│   ├── app/
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── budget.py
│   │   │   ├── category.py
│   │   │   ├── currency.py
│   │   │   ├── profile.py
│   │   │   └── transaction.py
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   ├── budget_repo.py
│   │   │   ├── category_repo.py
│   │   │   ├── common.py
│   │   │   ├── currency_repo.py
│   │   │   ├── profile_repo.py
│   │   │   └── transaction_repo.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── budgets.py
│   │   │   ├── categories.py
│   │   │   ├── expenses.py
│   │   │   ├── income.py
│   │   │   └── insights.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── budget.py
│   │   │   ├── category.py
│   │   │   ├── common.py
│   │   │   ├── expense.py
│   │   │   ├── income.py
│   │   │   └── insights.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── budget_service.py
│   │   │   ├── category_service.py
│   │   │   ├── common.py
│   │   │   ├── expense_service.py
│   │   │   ├── income_service.py
│   │   │   ├── insights_service.py
│   │   │   └── transaction_base.py
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── exceptions.py
│   │   └── main.py
│   ├── src/
│   │   ├── __init__.py
│   │   ├── expense.py
│   │   ├── income.py
│   │   ├── income_storage.py
│   │   ├── json_store.py
│   │   ├── main.py
│   │   ├── storage.py
│   │   └── utils.py
│   ├── __init__.py
│   └── .env.example
│
├── tracker/
│   ├── __init__.py
│   └── ... (existing legacy CLI modules)
│
├── supabase/
│   ├── migrations/
│   │   ├── 20261213000001_initial_schema.sql
│   │   ├── 20261213000002_rls_policies.sql
│   │   └── 20261213000003_revoke_excess_authenticated_grants.sql
│   └── seed.sql
│
├── tests/
│   ├── unit/
│   │   ├── test_auth_jwt.py
│   │   ├── test_calculate_total.py
│   │   ├── test_category_summary.py
│   │   ├── test_expense.py
│   │   ├── test_income.py
│   │   ├── test_schemas_and_decimal.py
│   │   ├── test_storage.py
│   │   └── test_validation.py
│   ├── integration/
│   │   ├── test_api_resources.py
│   │   ├── test_db_connection.py
│   │   └── test_rls_isolation.py
│   └── conftest.py
│
├── docs/
│   ├── PROJECT_STRUCTURE.md
│   ├── api-usage.md
│   ├── architecture.md
│   ├── data-dictionary.md
│   ├── database-design.md
│   └── migration-execution-report.md
│
├── .gitignore
├── AGENTS.md
├── main.py
├── README.md
└── requirements.txt
```

> **Note on existing files**: Local `.env` and `backend/.env` remain untracked (gitignored) at runtime and are intentionally omitted from versioned source trees. `backend/src/`, `tracker/`, and `main.py` are retained to preserve existing CLI functionality and unit tests.

---

## 4. Folder & File Responsibilities

### Root Files
| Path | Status | Responsibility & Code Type | Communicates With |
|---|---|---|---|
| `.gitignore` | Existing (retained) | Excludes `.env`, `backend/.env`, `.venv/`, caches, `node_modules/`, and personal `data/*.json` files. | Git |
| `AGENTS.md` | Existing (retained) | Project engineering, database, security, and milestone rules. | Development workflow |
| `requirements.txt` | Existing (to be modified) | Python runtime/test dependencies (`fastapi`, `uvicorn`, `sqlalchemy`, `psycopg[binary]`, `pydantic`, `pytest`, `httpx`, `python-dotenv`, plus planned `PyJWT[crypto]`). | Python `.venv` |
| `README.md` | Existing (to be updated) | Setup, run, and testing instructions updated as Phases 2–5 complete. | Developers |
| `main.py` | Existing (retained) | Legacy interactive CLI entry point. | `tracker/` |

### Backend (`backend/`)
| Path | Status | Responsibility & Code Type | Communicates With |
|---|---|---|---|
| `backend/app/main.py` | Existing (to be modified) | FastAPI app initialization, `lifespan` engine startup/shutdown, CORS, global exception handlers, router registration, `/api/health`, `/api/config`. | `routes/`, `database.py`, `config.py` |
| `backend/app/config.py` | Existing (to be modified) | Environment loader and typed settings for DB URL, pool mode/size, Supabase URL/JWKS/issuer/audience, currency defaults. | `backend/.env`, `database.py`, `auth.py` |
| `backend/app/database.py` | Existing (to be modified) | SQLAlchemy `Engine` (enforcing `sslmode=require` and non-privileged role checks), `sessionmaker`, transaction-local `set_config` RLS binding, `get_db_session()`. | `config.py`, `auth.py`, Supabase PostgreSQL |
| `backend/app/auth.py` | Planned | Bearer token extraction, Supabase JWT signature & claim verification (`exp`, `aud`, `iss`, `role`, UUID `sub`), `AuthenticatedUser` dependency (`get_current_user`). | `config.py`, `routes/`, `database.py` |
| `backend/app/routes/*.py` | Existing (to be modified) | Thin HTTP controllers (`expenses`, `income`, `categories`, `budgets`, `insights`) parsing inputs, enforcing auth dependency, calling services, returning schemas. | `auth.py`, `database.py`, `schemas/`, `services/` |
| `backend/app/schemas/*.py` | Existing (to be modified) | Pydantic v2 request/response DTOs and input validation (`Decimal` support, date/month patterns, hex color, non-empty strings). | `routes/`, `services/` |
| `backend/app/services/*.py` | Planned | Business logic: `Decimal` calculations quantized to `currency.minor_unit`, budget spent/remaining computation, analytics aggregations, category auto-resolution rules. | `routes/`, `repositories/`, `models/`, `schemas/` |
| `backend/app/repositories/*.py` | Planned | Pure SQLAlchemy data-access queries against PostgreSQL with explicit `WHERE user_id = :uid` and `deleted_at IS NULL` filters; SQLSTATE error mapping. | `services/`, `models/`, PostgreSQL |
| `backend/app/models/*.py` | Planned | SQLAlchemy 2.0 ORM definitions (`Currency`, `Profile`, `Category`, `Transaction`, `Budget`) matching Phase 1 DDL exactly. | `repositories/`, `database.py` |
| `backend/.env.example` | Existing (to be modified) | Placeholder environment template for `app_user` `DATABASE_URL`, pooler settings, and Supabase JWT config. | Developers |

### Frontend (`frontend/`)
| Path | Status | Responsibility & Code Type | Communicates With |
|---|---|---|---|
| `frontend/index.html` | Existing (to be replaced in Phase 4) | Semantic HTML5 shell loading CSS modules and ES module entry point `js/app.js` (no React root). | `css/`, `js/app.js` |
| `frontend/css/*.css` | Planned (replacing `src/style.css`) | Design tokens (`tokens.css`), app shell/grid (`layout.css`), cards/tables/modals (`components.css`), breakpoints (`responsive.css`). | `index.html` |
| `frontend/js/api.js` | Planned (replacing `src/api.ts`) | Vanilla `fetch` wrapper attaching `Authorization: Bearer <token>`, handling `204`, parsing FastAPI error payloads, and handling `401` expiry. | `auth.js`, FastAPI backend |
| `frontend/js/auth.js` | Planned | Supabase Auth sign-in, sign-up, sign-out, session token lifecycle, and auth state change listeners. | Supabase Auth API, `api.js`, `state.js` |
| `frontend/js/state.js` | Planned | Lightweight central state store (current user, active tab, selected month, cached records, loading/error banners). | `app.js`, `pages/` |
| `frontend/js/formatters.js` | Planned | `Intl.NumberFormat` currency formatting (`en-IN` / ISO 4217), ISO date/month helpers, HTML escaping for XSS safety. | `pages/`, `components/` |
| `frontend/js/csv.js` | Planned | RFC-4180 CSV serialization and client-side file download for financial reports. | `pages/reports.js` |
| `frontend/js/charts.js` | Planned | Pure JS/SVG or `<canvas>` bar chart (monthly cash flow) and donut/pie chart (category spending) without framework libraries. | `pages/overview.js`, `pages/analytics.js` |
| `frontend/js/app.js` | Planned | Application bootstrap, client-side tab/route switching, auth gate, initial data loading. | `auth.js`, `state.js`, `components/`, `pages/` |
| `frontend/components/*.js` | Planned | Reusable DOM builders (`sidebar.js`, `topbar.js`, `modal.js`, `tables.js`, `alerts.js`) with explicit DOM creation/escaping. | `app.js`, `pages/` |
| `frontend/pages/*.js` | Planned | View controllers for Overview, Transactions, Income, Categories, Budgets, Analytics, Reports, and Auth screens. | `api.js`, `components/`, `charts.js`, `csv.js` |
| `frontend/assets/` | Planned | Static icons/favicon/brand SVG assets. | `index.html`, `components/` |
| `frontend/.env.example` | Existing (to be modified in Phase 4) | Non-secret frontend environment placeholders (`API_BASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`). | Frontend config loader |

### Database, Legacy & Docs
| Path | Status | Responsibility & Code Type | Communicates With |
|---|---|---|---|
| `supabase/migrations/*.sql` | Existing (retained, locked) | Phase 1 versioned DDL, RLS policies, auth triggers, and grant revocations. | Supabase PostgreSQL |
| `supabase/seed.sql` | Existing (retained) | Development-only synthetic user, categories, transactions, and budgets. | Dev PostgreSQL |
| `backend/src/` & `tracker/` | Existing (retained) | Legacy JSON storage and CLI modules; preserved intact for CLI compatibility and existing unit tests. | `main.py`, `tests/unit/` |
| `tests/` | Existing (to be reorganized/expanded) | `unit/` (pure Python/schema/auth unit tests), `integration/` (API + PostgreSQL + RLS tests), and shared fixtures (`conftest.py`). | `backend/`, `tracker/` |
| `docs/` | Existing (retained + `PROJECT_STRUCTURE.md`) | Architecture, database design, data dictionary, migration report, and this structure specification. | Engineering team |

---

## 5. Frontend Architecture (Vanilla HTML5, CSS3 & JavaScript)

### 5.1 HTML Page Organization
- Single semantic `frontend/index.html` shell containing:
  - Unauthenticated **Auth View** container (sign-in / sign-up forms).
  - Authenticated **App Shell** container (`<aside class="sidebar">`, `<header class="topbar">`, `<main id="view-root">`, and `<div id="modal-root">` / `<div id="alert-root">`).
- Views switch dynamically inside `#view-root` via ES modules (`pages/*.js`) to preserve zero-reload navigation across tabs (`Overview`, `Transactions`, `Income`, `Categories`, `Budgets`, `Analytics`, `Reports`) while keeping HTML clean and modular.

### 5.2 CSS Organization
- **`tokens.css`**: Color palette (`#111b2e` sidebar, `#6258e8` primary accent, `#18b889` income, `#e66d76` expense), typography (`DM Sans` / `Manrope`), spacing, shadows, radii.
- **`layout.css`**: Fixed sidebar + main content grid, topbar, panel grid, dashboard 2-column grid, 4-column metric strip.
- **`components.css`**: Metric cards, data tables, category cards, budget progress bars, modals, search box, tags, alerts, loading bar, empty states.
- **`responsive.css`**: Media queries at `<= 1100px` (2-column metrics, stacked dashboard grid, narrower sidebar) and `<= 700px` (off-canvas slide-out sidebar drawer with scrim, single-column forms/summaries, wrapped topbar actions).

### 5.3 JavaScript Modules & Reusable UI Components
- Strict ES modules (`<script type="module" src="/js/app.js">`), avoiding `innerHTML` with unescaped user strings (`textContent` / safe DOM helper builders prevent XSS).
- **Reusable components** (`components/`):
  - `sidebar.js`: Brand header, workspace navigation buttons with transaction badge, currency indicator, user session footer + sign-out button.
  - `topbar.js`: Mobile drawer toggle, active view title, `YYYY-MM` period picker, refresh button, quick `Add expense` CTA.
  - `modal.js`: Accessible backdrop + form modal supporting Add/Edit for Expense, Income, Category, and Budget with client-side validation and category `<datalist>`/`<select>` filtering.
  - `tables.js`: Sortable/actionable Expense and Income tables with pagination controls and empty-state rendering.
  - `alerts.js`: Dismissible error banners and auto-dismissing success notices.

### 5.4 API Communication & Authentication Handling
- `auth.js` integrates with Supabase Auth (via Supabase JS client or Supabase Auth HTTP endpoints using the public `SUPABASE_URL` and `SUPABASE_ANON_KEY`) to sign in, sign up, refresh sessions, and expose `getAccessToken()`.
- `api.js` wraps `fetch()`:
  - Attaches `Authorization: Bearer <access_token>` and `Content-Type: application/json` on every API call.
  - On `401 Unauthorized`, attempts a single session refresh; if still unauthorized, clears client state and renders the Auth view.
  - On `204 No Content`, returns `undefined`; otherwise parses JSON or surfaces `detail` error messages cleanly.

### 5.5 Dashboard, Expense Management & Charts
- `overview.js` renders monthly summary metrics, cash-flow bar chart (`charts.js`), budget watch progress bars, and recent activity.
- `transactions.js`, `income.js`, `categories.js`, and `budgets.js` manage CRUD workflows, search/category/date filtering, and pagination (`skip`/`limit`).
- `analytics.js` renders yearly monthly cash-flow bars and monthly category-spending donut/pie breakdowns using lightweight Vanilla JS SVG/Canvas rendering (`charts.js`) with interactive tooltips—replacing `recharts` without adding a framework.

---

## 6. Backend Architecture

### Request Lifecycle Flow
```text
Frontend (Bearer JWT)
   │
   ▼
FastAPI Route (backend/app/routes/*.py)
   │  - Parses query/path/body via Pydantic schemas
   │  - Invokes Depends(get_current_user) & Depends(get_db_session)
   ▼
Authentication (backend/app/auth.py)
   │  - Verifies Supabase JWT signature (JWKS / configured secret)
   │  - Validates exp, aud="authenticated", iss, role="authenticated", UUID sub
   │  - Produces server-derived AuthenticatedUser(id=UUID)
   ▼
Database Session & RLS Binding (backend/app/database.py)
   │  - Acquires pooled connection as restricted `app_user`
   │  - Starts explicit transaction (`session.begin()`)
   │  - Executes `set_config('role', 'authenticated', true)`
   │    and `set_config('request.jwt.claim.*', ..., true)`
   ▼
Service Layer (backend/app/services/*.py)
   │  - Enforces business rules & Decimal minor-unit quantization
   │  - Maps domain records to API contracts
   ▼
Repository Layer (backend/app/repositories/*.py)
   │  - Executes SQLAlchemy ORM queries with explicit `WHERE user_id = :uid`
   │    and `deleted_at IS NULL` filters
   ▼
Supabase PostgreSQL
   │  - Evaluates RLS policies using `auth.uid()`
   │  - Enforces constraints, FKs, and category validation triggers
   │  - Commits or rolls back transaction (clearing local claims)
```

### Layer Responsibilities
- **FastAPI Application (`main.py`)**: Configures app metadata, CORS, `lifespan` (creates singleton SQLAlchemy `Engine` and `sessionmaker` at startup, disposes at shutdown), and global sanitized error handling.
- **API Routes (`routes/`)**: HTTP interface only—no direct SQL, no JSON file I/O, no `Decimal` business calculations. Never accepts `user_id` from client input.
- **Schemas (`schemas/`)**: Pydantic v2 validation for payloads, query bounds, and backward-compatible response serialization.
- **SQLAlchemy Models (`models/`)**: Declarative ORM mappings mirroring `public.currencies`, `profiles`, `categories`, `transactions`, and `budgets` (`UUID`, `NUMERIC(18, 4)`, `DATE`, `TIMESTAMPTZ`).
- **Repositories (`repositories/`)**: Encapsulate SQL queries, always accept `user_id: UUID` from the verified token, enforce explicit `user_id` predicates (defense in depth), and translate PostgreSQL `IntegrityError` SQLSTATEs (`23505`, `23503`, `23514`) into domain exceptions.
- **Services (`services/`)**: Coordinate transactions across repositories, perform `decimal.Decimal` arithmetic quantized to currency `minor_unit`, resolve/auto-create categories safely (`ON CONFLICT DO NOTHING` + `SELECT`), and compute budget rollups and analytics.
- **Authentication (`auth.py`)**: Stateless JWT verification using cached Supabase JWKS (`ES256`/`RS256`) with optional `HS256` support when configured; rejects `anon`, `service_role`, expired, or malformed tokens with `401`.
- **Database & Session Management (`database.py`)**: Guards against privileged DSNs (`postgres`, `service_role`), configures `QueuePool` (for Supavisor Session Pooler port `5432`) or `NullPool` + `prepare_threshold=None` (for Transaction Pooler port `6543`), and scopes every request to one `session.begin()` transaction with `set_config(..., true)`.
- **Configuration (`config.py`)**: Centralizes env loading (`backend/.env` without overriding process env) and exposes non-secret defaults alongside validated runtime settings.

---

## 7. Database Architecture (Phase 1 Approved Schema)

The approved schema in `supabase/migrations/` defines 5 tables in `public`:

| Table | Purpose | Key Columns & Types | Key Constraints, FKs & Indexes |
|---|---|---|---|
| `public.currencies` | ISO 4217 currency reference | `code CHAR(3) PK`, `name`, `symbol`, `minor_unit SMALLINT`, `is_active` | `code ~ '^[A-Z]{3}$'`, `minor_unit IN (0, 2, 3)`; coupled with `IMMUTABLE` function `public.currency_minor_unit(CHAR(3))`. |
| `public.profiles` | 1:1 user preferences & identity | `id UUID PK`, `email`, `full_name`, `default_currency CHAR(3)`, `locale`, `deleted_at` | `id -> auth.users(id) ON DELETE CASCADE`; `default_currency -> currencies(code)`; trigger `trg_profiles_updated_at`; synced by `SECURITY DEFINER` triggers on `auth.users`. |
| `public.categories` | Per-user expense/income tags | `id UUID PK`, `user_id UUID`, `name`, `kind`, `color CHAR(7)`, `is_archived` | `user_id -> profiles(id) ON DELETE CASCADE`; `UNIQUE (id, user_id)`; disjoint partial unique indexes `uq_categories_user_name_expense_slot` and `uq_categories_user_name_income_slot`; `trg_categories_validate_kind_change`. |
| `public.transactions` | Unified expense & income ledger | `id UUID PK`, `user_id UUID`, `category_id UUID`, `transaction_type`, `description`, `category_name`, `amount NUMERIC(18,4)`, `currency CHAR(3)`, `transaction_date`, `deleted_at` | `transaction_type IN ('expense','income')`; amount > 0 matching currency `minor_unit`; composite FK `(category_id, user_id) -> categories(id, user_id) ON DELETE SET NULL (category_id)`; partial indexes on `(user_id, transaction_type, transaction_date DESC, id DESC)` and `(user_id, transaction_date DESC, id DESC)` where `deleted_at IS NULL`; `trg_transactions_validate_category`. |
| `public.budgets` | Monthly category spending caps | `id UUID PK`, `user_id UUID`, `category_id UUID`, `category_name`, `budget_month DATE`, `amount NUMERIC(18,4)`, `currency CHAR(3)`, `deleted_at` | `EXTRACT(DAY FROM budget_month) = 1`; amount > 0 matching currency `minor_unit`; composite FK `(category_id, user_id) -> categories(id, user_id) ON DELETE SET NULL (category_id)`; partial unique index `uq_budgets_user_cat_month_currency` where `deleted_at IS NULL`; `trg_budgets_validate_category`. |

### Row Level Security & Grants (Applied in `000002` & `000003`)
- RLS is **enabled** on all 5 tables with **16 policies** scoped `TO authenticated`:
  - `currencies`: `SELECT` where `is_active = TRUE`.
  - `profiles`: `SELECT`, `INSERT`, `UPDATE` where `auth.uid() IS NOT NULL AND auth.uid() = id`.
  - `categories`, `transactions`, `budgets`: `SELECT`, `INSERT`, `UPDATE`, `DELETE` where `auth.uid() IS NOT NULL AND auth.uid() = user_id` (plus category ownership/kind checks on `transactions` and `budgets` writes).
- `PUBLIC` and `anon` have **zero** table privileges. `authenticated` holds only the 16 exact CRUD privileges required by the policies (no `TRUNCATE`, `REFERENCES`, or `TRIGGER`).

---

## 8. Authentication & Security Architecture

### End-to-End Request Security Flow
1. **User Authentication (Planned in Phase 4)**: User signs in/up through **Supabase Auth**.
2. **Token Issuance**: Frontend receives a short-lived Supabase Auth **access token** (JWT).
3. **API Request**: Frontend sends `Authorization: Bearer <access_token>` to FastAPI.
4. **JWT Verification (Planned in Phase 2)**: FastAPI (`auth.py`) verifies cryptographic signature, `exp`, `aud = "authenticated"`, `iss`, `role = "authenticated"`, and UUID `sub`. Invalid/missing tokens fail immediately with `401`.
5. **Server-Side Identity Derivation**: FastAPI extracts `user_id` strictly from verified token `sub`—never from client body/query parameters.
6. **Transaction-Local RLS Binding (Planned in Phase 2)**: Inside `session.begin()`, FastAPI executes:
   - `set_config('role', 'authenticated', true)`
   - `set_config('request.jwt.claim.sub', :sub, true)`
   - `set_config('request.jwt.claim.role', 'authenticated', true)`
   - `set_config('request.jwt.claims', :claims_json, true)`
   Because `is_local = true`, PostgreSQL automatically clears these settings on `COMMIT` or `ROLLBACK`, preventing identity leakage across pooled connections.
7. **Database Enforcement (Completed in Phase 1)**: PostgreSQL evaluates RLS policies via `auth.uid()` and enforces composite ownership FKs.
8. **Scoped Response**: FastAPI returns only records belonging to the authenticated user.

### Restricted `app_user` Role (Pending Phase 2 Provisioning)
- FastAPI must connect using a dedicated **`app_user`** role (`NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`) with only `USAGE ON SCHEMA public` and `GRANT authenticated TO app_user`.
- Because `app_user` is `NOINHERIT` and has zero direct table grants, any accidental query outside an authenticated transaction fails closed with `permission denied`.
- **Why `postgres` and `service_role` are prohibited for app requests**: Both bypass RLS (`BYPASSRLS` / table owner privileges). A single missing `WHERE` clause or bug in application code would expose every user's financial data.

---

## 9. API Communication

All API endpoints live under `/api/*` using JSON payloads (`Content-Type: application/json`). Public metadata endpoints remain unauthenticated; all personal data endpoints require `Authorization: Bearer <token>` starting in Phase 2/3.

### Confirmed Endpoint Inventory
| Resource | Endpoints | Query Params & Contract Notes |
|---|---|---|
| **Health & Config** | `GET /api/health`, `GET /api/config` | Public metadata (`status`, `currency`, `currency_symbol`). |
| **Expenses** | `GET /api/expenses`, `POST /api/expenses`, `GET /api/expenses/{expense_id}`, `PUT /api/expenses/{expense_id}`, `DELETE /api/expenses/{expense_id}` | Filters: `search`, `category`, `start_date`, `end_date`, `skip`, `limit` (`1..200`). Maps to `transactions` (`transaction_type = 'expense'`). |
| **Income** | `GET /api/income`, `POST /api/income`, `GET /api/income/{income_id}`, `PUT /api/income/{income_id}`, `DELETE /api/income/{income_id}` | Filters: `search`, `source`, `start_date`, `end_date`, `skip`, `limit` (`1..200`). Maps to `transactions` (`transaction_type = 'income'`). |
| **Categories** | `GET /api/categories`, `POST /api/categories`, `PUT /api/categories/{category_id}`, `DELETE /api/categories/{category_id}` | Filter: `kind` (`expense` \| `income` \| `both`; returns matching kind + `both`). Returns `409` on duplicate active slot. |
| **Budgets** | `GET /api/budgets`, `POST /api/budgets`, `PUT /api/budgets/{budget_id}`, `DELETE /api/budgets/{budget_id}` | Filter: `month` (`YYYY-MM`). Maps `month` <-> `budget_month` (`YYYY-MM-01`). Computes `spent`, `remaining`, `over_budget`. Returns `409` on duplicate `(category, month, currency)`. |
| **Dashboard** | `GET /api/dashboard/summary` | Query: `month` (`YYYY-MM`, defaults to current month). Returns monthly & all-time totals, `transaction_count`, and up to 8 `recent_transactions`. |
| **Analytics** | `GET /api/analytics/monthly`, `GET /api/analytics/categories` | `monthly`: `year` (`2000..2100`), returns 12 monthly buckets (`income`, `expenses`, `balance`). `categories`: `month` (`YYYY-MM`), returns sorted category totals. |
| **Reports** | `GET /api/reports` | Filters: `start_date`, `end_date`. Returns `total_income`, `total_expenses`, `net_balance`, counts, and itemized `expenses` + `income` lists. |

---

## 10. Testing Structure

All tests use **synthetic users and synthetic financial data only**—never real credentials or real financial records.

| Category | Location | Purpose |
|---|---|---|
| **Unit Tests** | `tests/unit/` | Fast, offline tests for `backend/src/` and `tracker/` models/storage (`test_expense.py`, `test_income.py`, `test_storage.py`, `test_validation.py`, `test_calculate_total.py`, `test_category_summary.py`), plus planned JWT parser tests (`test_auth_jwt.py`) and `Decimal` / Pydantic schema validation (`test_schemas_and_decimal.py`). |
| **API Tests** | `tests/integration/test_api_resources.py` | FastAPI `TestClient` tests verifying endpoint status codes (`200`, `201`, `204`, `400`, `401`, `404`, `409`, `422`), search/filter/pagination, budget spend math, and backward-compatible JSON shapes. |
| **Database Integration Tests** | `tests/integration/test_db_connection.py` | Verifies PostgreSQL connectivity, `app_user` role guard (rejecting `postgres`/`service_role` in app config), DB CHECK constraints, currency minor units, and category triggers. |
| **Authentication & RLS Isolation Tests** | `tests/unit/test_auth_jwt.py`, `tests/integration/test_rls_isolation.py` | Tests valid/expired/tampered/wrong-`aud`/wrong-`iss`/missing/`service_role` JWTs; User A vs User B endpoint isolation; `anon` & raw `app_user` denial; `pool_size=1` connection reuse without identity leakage; transaction rollback safety; `app_user` `NOBYPASSRLS` verification. |
| **Frontend E2E Tests** | Future Playwright suite (Phase 5) | Browser tests (per `AGENTS.md`) verifying auth flow, CRUD modals, search, budget bars, charts, CSV export, and mobile responsive layout against the Vanilla JS UI. |

---

## 11. Environment Configuration

- **`.env` / `backend/.env` (Gitignored)**: Local runtime secrets; never committed, logged, or exposed in error messages or frontend bundles.
- **`backend/.env.example` / `frontend/.env.example` (Committed)**: Placeholder templates documenting required keys without real values.

| Variable | File | Secret? | Purpose |
|---|---|---|---|
| `DATABASE_URL` | `backend/.env` | **Yes** | PostgreSQL connection string using restricted `app_user.<project_ref>` over SSL (`sslmode=require`) via Supabase pooler. |
| `DB_POOL_MODE` / `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | `backend/.env` | No | Controls `session` (`QueuePool`) vs `transaction` (`NullPool` + `prepare_threshold=None`) SQLAlchemy pooling. |
| `SUPABASE_URL` | `backend/.env` & `frontend/.env` | No | Project API URL; used by backend for JWKS/issuer and by frontend for Supabase Auth. |
| `SUPABASE_JWKS_URL` / `SUPABASE_JWT_ISSUER` / `SUPABASE_JWT_AUDIENCE` | `backend/.env` | No | JWT verification endpoints and expected `iss` / `aud` (`authenticated`) claims. |
| `SUPABASE_JWT_SECRET` *(only if HS256)* | `backend/.env` | **Yes** | Symmetric JWT secret if project uses HS256 instead of JWKS asymmetric keys. Never exposed to frontend. |
| `SUPABASE_SERVICE_ROLE_KEY` | Never in app runtime/frontend | **Critical Secret** | Admin key bypassing RLS; **must not** be configured in `frontend/` or normal FastAPI request handlers. |
| `VITE_API_BASE_URL` / `API_BASE_URL` | `frontend/.env` | No | Base URL of the FastAPI server (`http://127.0.0.1:8000` in dev). |
| `SUPABASE_ANON_KEY` | `frontend/.env` | Public client key | Safe for browser Supabase Auth client only when paired with strict PostgreSQL RLS (`000002` + `000003`). |

---

## 12. Development Phases

| Phase | Scope | Status |
|---|---|---|
| **Phase 1: Database Foundation & Security** | Schema design (`000001`), RLS policies & `auth.users` sync triggers (`000002`), least-privilege `authenticated` grants (`000003`), data dictionary, database design & migration execution report. | **Completed & Verified** |
| **Phase 2: Backend Foundation, Auth & DB Integration** | Restricted `app_user` role, `PyJWT[crypto]`, `auth.py`, SQLAlchemy `Engine`/`Session` lifespan, `set_config(..., true)` RLS context binding, ORM models, and auth/pool-reuse tests. | **Completed** |
| **Phase 3: Backend APIs & Business Logic** | Repositories, `Decimal` services, PostgreSQL-backed `/api/expenses`, `/api/income`, `/api/categories`, `/api/budgets`, `/api/dashboard/summary`, `/api/analytics/*`, `/api/reports`, `/api/reports/export`, `/api/currencies`, and full test suite. | **Completed** |
| **Phase 4: Frontend Implementation & API Integration** | Transition `frontend/` to Vanilla HTML5/CSS3/ES6+ JavaScript preserving all existing views/styles/responsive design; integrate Supabase Auth login/signup/recovery and authenticated Bearer API calls across Dashboard, Transactions, Expenses, Income, Categories, Budgets, Analytics, Reports (CSV), and Settings. | **Completed** |
| **Phase 5: End-to-End Testing, Security Validation & Deployment** | Full `pytest` + Playwright E2E suite, security/RLS audit, production pooler tuning (`6543` if multi-worker), and deployment checklist. | **Planned** |

---

## 13. Coding Standards

- **Naming Conventions**: `snake_case` for Python modules, functions, variables, and SQL columns; `PascalCase` for Python classes/ORM models/Pydantic schemas; `kebab-case` or lowercase `snake_case` for CSS classes and Vanilla JS filenames; `camelCase` for JS variables/functions.
- **Separation of Concerns**: Routes handle HTTP only; Services own business logic and `Decimal` math; Repositories own SQLAlchemy queries; Models define table structure; Schemas define validation/serialization.
- **Reusable Components**: Shared Vanilla JS UI helpers (`modal`, `tables`, `alerts`, `formatters`) and shared Python helpers (currency minor-unit quantization, pagination, category lookup) eliminate duplicated logic.
- **Error Handling**: Catch specific `SQLAlchemyError` / `IntegrityError` SQLSTATEs (`23505` -> `409`, `23503`/`23514` -> `400`/`422`) without leaking SQL strings or credentials; redact URLs in any connection error messages.
- **Input Validation**: Validate all payloads via Pydantic v2 (`min_length`, `max_length`, `gt=0`, finite decimals, ISO dates, `YYYY-MM` month regex, hex color regex) backed by PostgreSQL CHECK constraints.
- **Decimal Financial Calculations**: All monetary math in Python services uses `decimal.Decimal` (never binary `float`) quantized to `currency.minor_unit` (`0`, `2`, or `3` decimal places).
- **Security**: Never trust client-supplied `user_id`; never expose `service_role` or `postgres` credentials; enforce both PostgreSQL RLS and explicit repository `WHERE user_id = :uid` filters; escape any dynamic text rendered in Vanilla JS DOM nodes.
- **Testing & Documentation**: Add unit + integration tests for every business operation and security boundary; keep docstrings, `docs/data-dictionary.md`, and `docs/architecture.md` synchronized with code changes.

---

## 14. Existing Functionality to Preserve

Phase 2–4 upgrades must retain **100% feature parity** with the existing application:
- **Dashboard (`/api/dashboard/summary`)**: Monthly income, expenses, balance, all-time totals, monthly transaction count, budget watch preview, and recent 8 transactions.
- **Expense & Income Management (`/api/expenses`, `/api/income`)**: Create, list, view by ID, edit, and delete records with validation and confirmation prompts.
- **Categories (`/api/categories`)**: Create, list (filtered by `kind`), edit, and delete/archive categories with `expense`/`income`/`both` types and hex color swatches.
- **Search, Filtering & Pagination**: Case-insensitive text search across descriptions/categories/sources, category/source filters, `start_date`/`end_date` range filters, and `skip`/`limit` pagination.
- **Monthly Budgets (`/api/budgets`)**: Create, list by `YYYY-MM`, edit, delete, and compute `spent`, `remaining`, and `over_budget` status.
- **Analytics (`/api/analytics/monthly`, `/api/analytics/categories`)**: 12-month cash-flow breakdown for a selected year and category spending breakdown for a selected month.
- **Reports & CSV Export (`/api/reports`)**: Date-range financial summary and client-side CSV export (`paisaflow-report.csv`).
- **Responsive UI**: Desktop fixed sidebar, tablet 2-column grid, and mobile slide-out drawer with scrim and touch-friendly controls.
- **Legacy CLI Tools (`main.py`, `backend/src/main.py`)**: Keep existing CLI scripts and their JSON unit tests working without breaking changes.
