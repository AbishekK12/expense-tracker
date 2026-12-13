# PaisaFlow — Personal Expense Tracker

A multi-user personal finance and expense tracking application with a zero-build Vanilla HTML5/CSS3/ES6+ JavaScript frontend, Supabase Auth integration, layered Python/FastAPI backend, Supabase PostgreSQL + Row Level Security (RLS), exact `Decimal` monetary calculations, and preserved legacy CLI tools. Default currency is configured to INR (`₹`).

## Architecture Overview

- **Frontend (`frontend/`)**: Zero-build Vanilla HTML5, modular CSS3 (`tokens`, `layout`, `components`, `responsive`), and ES6+ JavaScript (`js/`, `components/`, `pages/`) using `@supabase/supabase-js` v2 strictly for authentication/session management and `fetch` with Bearer JWTs for all FastAPI calls.
- **Backend (`backend/app/`)**: `routes -> services -> repositories -> models -> schemas`
  - **Authentication (`auth.py`)**: Verifies Supabase Auth Bearer JWTs (`ES256`, `RS256`, `EdDSA` via JWKS or `HS256` when configured), validating `exp`, `aud`, `iss`, `role == "authenticated"`, and UUID `sub`.
  - **Database (`database.py`)**: Connects exclusively as the restricted non-bypass PostgreSQL role (`app_user`) using SQLAlchemy 2.x + `psycopg` 3 and binds transaction-local RLS context (`set_config(..., true)`) inside every request transaction.
  - **Precision & Multi-Currency Safety**: All financial arithmetic uses `decimal.Decimal` quantized to each currency's ISO 4217 `minor_unit` (`0`, `2`, or `3`). Dashboard, analytics, and report endpoints never mix distinct currencies into combined totals.
- **Database (`supabase/migrations/`)**: Versioned SQL migrations defining `currencies`, `profiles`, `categories`, `transactions`, `budgets`, composite ownership foreign keys, validation triggers, and RLS policies.
- **Legacy CLI & JSON Storage (`main.py`, `backend/src/`, `tracker/`)**: Preserved intact for backward compatibility and regression testing.

## Frontend Architecture & Folder Structure

```text
frontend/
├── assets/
│   └── favicon.svg
├── css/
│   ├── tokens.css         # CSS custom properties (colors, typography, spacing, shadows, radii)
│   ├── layout.css         # Sidebar shell, topbar, auth layout, responsive grids
│   ├── components.css     # Buttons, cards, tables, modals, filters, charts, alerts, skeletons
│   └── responsive.css     # Tablet (<=1100px) and mobile drawer (<=700px) breakpoints
├── js/
│   ├── config.js          # Runtime public config loader & service_role browser guard
│   ├── auth.js            # Supabase Auth session lifecycle (login, signup, reset, token refresh)
│   ├── api.js             # FastAPI fetch client (Bearer JWT, 401 refresh, error mapping, CSV Blob download)
│   ├── state.js           # Central observable application state & hash router
│   ├── formatters.js      # Intl.NumberFormat currency formatting, safe DOM builder, inline SVG icons
│   ├── validators.js      # Client-side validation matching Pydantic v2 schemas
│   ├── charts.js          # Vanilla JS SVG grouped bar, trend line, and donut charts with tooltips
│   └── app.js             # Bootstrap, auth gate, workspace hydration, page rendering
├── components/
│   ├── sidebar.js         # Primary workspace navigation, currency badge, user footer, sign out
│   ├── topbar.js          # Mobile drawer toggle, period (YYYY-MM) picker, currency switcher, refresh, CTA
│   ├── alerts.js          # Error/success banners, loading bar, skeletons, empty states
│   ├── modal.js           # Add/Edit record modals, detail viewer, destructive confirmation dialogs
│   ├── tables.js          # Sortable responsive tables with row actions
│   └── pagination.js      # Backend skip/limit/total pagination bar
├── pages/
│   ├── _helpers.js        # Shared page helpers
│   ├── auth.js            # Login, registration, forgot password, password reset, auth loading
│   ├── overview.js        # Dashboard KPIs, cash-flow/expense/category charts, budgets, recent activity
│   ├── transactions.js    # Unified chronological ledger across expenses and income
│   ├── expenses.js        # Full expense CRUD, search, category/date/amount/currency filters, sort, pagination
│   ├── income.js          # Full income CRUD, search, source/date/amount/currency filters, sort, pagination
│   ├── categories.js      # Category CRUD, kind/search/archived filters, archive/restore/permanent delete
│   ├── budgets.js         # Monthly budget summary, category progress bars, over-budget alerts, CRUD
│   ├── analytics.js       # Monthly overview, trends, category breakdown, budget analysis, comparison
│   ├── reports.js         # Date-range/month/category/type reports & authenticated CSV download
│   └── settings.js        # Verified account info (/api/auth/me), display name & password updates, logout
├── env.example.js         # Public client config template
├── env.js                 # Local static client config (public URL + anon key only)
├── .env.example           # Environment variable placeholders
└── index.html             # Semantic HTML5 shell
```

## Requirements

- Python 3.10+
- Supabase PostgreSQL database with `app_user` credentials configured in `backend/.env`
- A modern browser with ES module support (no Node.js build step required)

## Environment Variables

### Backend (`backend/.env`)

Copy [backend/.env.example](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/backend/.env.example) to `backend/.env` and configure:

- `DATABASE_URL` — PostgreSQL DSN for the restricted `app_user` role (`sslmode=require`, never `postgres` or `service_role`).
- `DB_POOL_MODE` — `auto` (default), `session` (port `5432`), or `transaction` (port `6543`).
- `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE` — SQLAlchemy pool settings.
- `SUPABASE_URL` — Supabase project URL.
- `SUPABASE_JWT_AUDIENCE` — Expected JWT audience (`authenticated`).
- `SUPABASE_JWKS_URL`, `SUPABASE_JWT_ISSUER` — Optional overrides (auto-derived from `SUPABASE_URL`).
- `SUPABASE_JWT_SECRET` — Optional, only for projects using HS256 JWT signing.
- `CORS_ORIGINS` — Optional comma-separated list of allowed frontend origins (defaults to `http://localhost:5173,http://127.0.0.1:5173`).
- `TEST_ADMIN_DATABASE_URL` — Optional test-only environment variable (never used by the app runtime) for seeding synthetic `auth.users` rows in `test_pooled_connection_reuse_and_user_isolation`.

### Frontend (`frontend/env.js` & `frontend/.env.example`)

Configure public client settings in [frontend/env.js](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/frontend/env.js) (see [frontend/env.example.js](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/frontend/env.example.js) and [frontend/.env.example](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/frontend/.env.example)):

- `API_BASE_URL` — FastAPI backend base URL (e.g. `http://127.0.0.1:8000`).
- `SUPABASE_URL` — Public Supabase project URL.
- `SUPABASE_ANON_KEY` — Public Supabase anon/publishable key. **Never** put `service_role` keys or database credentials in frontend configuration.

For local testing without editing `frontend/env.js`, the Login page also provides a collapsible **Supabase Client Configuration** form stored in `sessionStorage` for the active browser tab (with an automatic guard that rejects `service_role` tokens).

Never commit `.env` or `backend/.env` to Git or expose secrets in logs or documentation.

## Running Backend & Frontend (PowerShell)

From the project root:

```powershell
py -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.app.main:app --reload
```

In a second terminal from the project root, serve the Vanilla HTML/CSS/JS frontend on port `5173` (matching FastAPI's default `CORS_ORIGINS`):

```powershell
.\.venv\Scripts\python.exe -m http.server 5173 --directory frontend --bind 127.0.0.1
```

- Frontend URL: `http://127.0.0.1:5173`
- API base URL: `http://127.0.0.1:8000`
- OpenAPI / Swagger docs: `http://127.0.0.1:8000/docs`

### Production Deployment

Because `frontend/` uses standard HTML5, CSS3, and ES modules with no build step, the entire `frontend/` directory can be deployed directly to any static host (Vercel, Cloudflare Pages, Netlify, Nginx, S3+CloudFront) with `frontend/env.js` populated with the production `API_BASE_URL`, `SUPABASE_URL`, and `SUPABASE_ANON_KEY` (and matching origin added to backend `CORS_ORIGINS`).

## API Endpoints

See [docs/api-usage.md](file:///d:/Downloads/expense-tracker-main/expense-tracker-main/docs/api-usage.md) for full request/response contracts and synthetic examples.

| Area | Endpoints | Auth |
|---|---|---|
| Health & Config | `GET /api/health`, `GET /api/config` | Public |
| Auth & Currencies | `GET /api/auth/me`, `GET /api/currencies` | Bearer JWT |
| Expenses | `GET/POST /api/expenses`, `GET/PUT/DELETE /api/expenses/{expense_id}` | Bearer JWT |
| Income | `GET/POST /api/income`, `GET/PUT/DELETE /api/income/{income_id}` | Bearer JWT |
| Categories | `GET/POST /api/categories`, `GET/PUT/DELETE /api/categories/{category_id}` | Bearer JWT |
| Budgets | `GET/POST /api/budgets`, `GET/PUT/DELETE /api/budgets/{budget_id}` | Bearer JWT |
| Dashboard | `GET /api/dashboard/summary` | Bearer JWT |
| Analytics | `GET /api/analytics/monthly`, `/trends`, `/categories`, `/budgets`, `/comparison` | Bearer JWT |
| Reports & Export | `GET /api/reports`, `/categories`, `/monthly`, `/export` (CSV) | Bearer JWT |

## Running Tests

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

- All tests use synthetic users and synthetic financial data only.
- Live PostgreSQL connection and RLS tests run automatically when `DATABASE_URL` (`app_user`) is configured; `test_pooled_connection_reuse_and_user_isolation` additionally requires `TEST_ADMIN_DATABASE_URL` to seed synthetic `auth.users` rows and skips cleanly if unset.

## Known Limitations & Remaining Work

- **Profile Persistence (`public.profiles`)**: `Settings` updates display name and password via Supabase Auth (`updateUser`) and switches the active workspace display currency in-session (`GET /api/currencies`), but FastAPI does not currently expose a `PUT/PATCH /api/profile` endpoint to persist `default_currency` or `locale` in `public.profiles`.
- **Expense Payment Method**: The `public.transactions` schema and FastAPI `ExpenseCreate`/`ExpenseResponse` schemas do not include a `payment_method` field, so the frontend does not invent one.
- **Browser E2E Suite (Phase 5)**: Automated Playwright UI tests and live Supabase Auth end-to-end browser verification with a configured `SUPABASE_ANON_KEY` remain to be executed in Phase 5.
- **Full Live Multi-User DB Write Test**: `test_pooled_connection_reuse_and_user_isolation` requires `TEST_ADMIN_DATABASE_URL` to seed synthetic `auth.users` rows.
