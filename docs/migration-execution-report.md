# PaisaFlow — Phase 1 Dev Migration Execution Report

**Execution Date:** 2026-12-13  
**Target Environment:** PaisaFlow Supabase Cloud Development Project (Session Pooler, `sslmode=require`)  
**Scope Executed:** Pre-flight checks, `20261213000001_initial_schema.sql`, `20261213000002_rls_policies.sql`, `20261213000003_revoke_excess_authenticated_grants.sql`, and post-migration read-only verification queries.  
**Not Executed:** `supabase/seed.sql` (skipped per instructions) and live two-user RLS / constraint behavior tests (pending).

---

## 1. Execution Summary

| Step | Action | Status | Observed Output / Notes |
|---|---|---|---|
| 1 | PostgreSQL version & public schema check | **PASS** | `PostgreSQL 17.12` (`server_version_num = 170012 >= 15`), `current_database() = postgres`, `current_user = postgres`, `public` tables = `[]` |
| 2 | Apply `supabase/migrations/20261213000001_initial_schema.sql` (once) | **PASS** | Created 5 tables (`currencies`, `profiles`, `categories`, `transactions`, `budgets`), 154 ISO 4217 rows, functions, constraints, indexes, and triggers |
| 3 | Apply `supabase/migrations/20261213000002_rls_policies.sql` (once) | **PASS** | Enabled RLS on all 5 tables, created 16 RLS policies, created `SECURITY DEFINER` `auth.users` sync triggers (`on_auth_user_created`, `on_auth_user_updated`) |
| 4 | Verification Q1: Tables & RLS flags | **PASS** | All 5 tables present with `rowsecurity = True` |
| 5 | Verification Q2: Currency count & spot check | **PASS** | `154` currencies; `IDR=2`, `INR=2`, `JPY=0`, `KWD=3`, `USD=2` match `public.currency_minor_unit()` |
| 6 | Verification Q3: Constraints | **PASS** | `66` constraint rows verified across `currencies`, `profiles`, `categories`, `transactions`, `budgets` (including `fk_transactions_category_owner`, `fk_budgets_category_owner`, `uq_categories_id_user`, `chk_budgets_month_first_day`, `chk_transactions_amount_currency_scale`) |
| 7 | Verification Q4: Indexes | **PASS** | `16` indexes verified (5 PKs, 1 `uq_categories_id_user`, 10 explicit indexes) |
| 8 | Verification Q5: Triggers | **PASS** | `11` rows in `information_schema.triggers` (`on_auth_user_created`, `on_auth_user_updated` on `auth.users`, plus 7 trigger definitions on `public.*` where `INSERT OR UPDATE` triggers expand into 2 rows) |
| 9 | Verification Q6: Functions & `search_path` | **PASS** | All `7` functions configured with `search_path=""`; `handle_new_user` and `handle_user_updated` have `prosecdef = True`; remaining 5 are `SECURITY INVOKER` (`prosecdef = False`) |
| 10 | Verification Q7a: RLS policies | **PASS** | `16` RLS policies active (`currencies`: 1, `profiles`: 3, `categories`: 4, `transactions`: 4, `budgets`: 4), all scoped to `authenticated` |
| 11 | Verification Q7b (Initial): Role table grants | **FAIL** *(Remediated in Step 12)* | Initial check caught `35` Supabase default grants on `authenticated` (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`). |
| 12 | Apply `supabase/migrations/20261213000003_revoke_excess_authenticated_grants.sql` (once) | **PASS** | Revoked `ALL` from `PUBLIC`, `anon`, `authenticated` on all 5 tables and re-granted strict least-privilege rights to `authenticated`. |
| 13 | Post-000003 Verification: Role table grants (`role_table_grants`) | **PASS** | `16` rows for `authenticated` (`currencies`: `SELECT`; `profiles`: `SELECT, INSERT, UPDATE`; `categories`/`transactions`/`budgets`: `SELECT, INSERT, UPDATE, DELETE`); `0` rows for `anon` and `PUBLIC`. |
| 14 | Post-000003 Verification: Forbidden privileges (`TRUNCATE`, `REFERENCES`, `TRIGGER`) | **PASS** | `0` rows returned for `PUBLIC`, `anon`, and `authenticated`. |
| 15 | Post-000003 Verification: Effective inherited privileges (`pg_auth_members` & `has_table_privilege`) | **PASS** | `0` inherited role memberships for `authenticated` or `anon`; `has_table_privilege()` confirms `0` effective table privileges for `anon` and exactly the `16` intended privileges for `authenticated`. Other non-admin role is `service_role` only (`35` standard Supabase privileges; never exposed or used in app requests). |
| 16 | Post-000003 Verification: RLS enabled & policy count | **PASS** | All `5` tables retain `rowsecurity = True` and all `16` RLS policies remain present. |

---

## 2. Detailed Verification Outputs

### Tables & RLS (`pg_tables`)
- `budgets`: `rowsecurity = True`
- `categories`: `rowsecurity = True`
- `currencies`: `rowsecurity = True`
- `profiles`: `rowsecurity = True`
- `transactions`: `rowsecurity = True`

### Currencies (`public.currencies` vs `public.currency_minor_unit`)
- Total rows in `public.currencies`: `154`
- Spot check `(code, minor_unit, fn_minor_unit)`:
  - `IDR`: `(2, 2)`
  - `INR`: `(2, 2)`
  - `JPY`: `(0, 0)`
  - `KWD`: `(3, 3)`
  - `USD`: `(2, 2)`

### Functions (`pg_proc`)
- `currency_minor_unit`: `prosecdef = False`, `proconfig = ['search_path=""']`
- `handle_new_user`: `prosecdef = True`, `proconfig = ['search_path=""']`
- `handle_user_updated`: `prosecdef = True`, `proconfig = ['search_path=""']`
- `set_updated_at`: `prosecdef = False`, `proconfig = ['search_path=""']`
- `validate_budget_category`: `prosecdef = False`, `proconfig = ['search_path=""']`
- `validate_category_kind_change`: `prosecdef = False`, `proconfig = ['search_path=""']`
- `validate_transaction_category`: `prosecdef = False`, `proconfig = ['search_path=""']`

### Final Role Table Grants (`000003` Applied — Verified)
- `PUBLIC` and `anon`: **0 grants** (`has_table_privilege` = `False` for all privileges across all 5 tables).
- `authenticated` (**16 grants**, `0` inherited memberships in `pg_auth_members`):
  - `public.currencies`: `SELECT`
  - `public.profiles`: `INSERT`, `SELECT`, `UPDATE`
  - `public.categories`: `DELETE`, `INSERT`, `SELECT`, `UPDATE`
  - `public.transactions`: `DELETE`, `INSERT`, `SELECT`, `UPDATE`
  - `public.budgets`: `DELETE`, `INSERT`, `SELECT`, `UPDATE`
- `TRUNCATE`, `REFERENCES`, `TRIGGER` for `PUBLIC`, `anon`, `authenticated`: **0 grants**.
- `service_role`: `35` default Supabase privileges (reserved for Supabase admin contexts; never used by FastAPI request sessions or frontend clients).

---

## 3. Security & Functional Testing Not Yet Performed

Successful DDL execution and privilege verification **do not** constitute runtime security or behavioral verification. The following checks remain **NOT YET PERFORMED**:
1. Cross-user RLS isolation tests with two synthetic authenticated users (`User A` vs `User B`) and `anon`.
2. Provisioning and testing the restricted Phase 2 application role (`app_user`, `NOBYPASSRLS`, `GRANT authenticated TO app_user`) with transaction-local `set_config(..., true)` claims and pooled connection reuse.
3. Runtime constraint & trigger tests (currency minor-unit rejection, unsupported currency `'XXX'`, `budget_month` non-first-day rejection, archived category block, `validate_category_kind_change()` narrowing block, composite FK `ON DELETE SET NULL (category_id)`).
4. Live `auth.users` signup/update trigger firing (`on_auth_user_created`, `on_auth_user_updated`).
