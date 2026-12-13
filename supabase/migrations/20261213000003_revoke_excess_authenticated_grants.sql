-- PaisaFlow Phase 1 Corrective Migration: Revoke Excess Default Grants
-- Target: Supabase PostgreSQL (PostgreSQL >= 15)
-- Purpose:
--   Supabase default privileges in schema public grant ALL table privileges
--   (including TRUNCATE, REFERENCES, TRIGGER, DELETE) to `authenticated` on
--   newly created tables. Migration 000002 revoked privileges only from PUBLIC
--   and anon, leaving excess grants on `authenticated`.
--   This additive migration resets table grants to strict least privilege
--   matching the existing RLS policies without modifying 000001 or 000002.

BEGIN;

-- Ensure PUBLIC and anon remain completely without table privileges, and clear
-- Supabase default privileges (TRUNCATE, REFERENCES, TRIGGER, excess DELETE/INSERT/UPDATE)
-- from authenticated before re-applying minimum required grants.
REVOKE ALL ON TABLE
    public.currencies,
    public.profiles,
    public.categories,
    public.transactions,
    public.budgets
FROM PUBLIC, anon, authenticated;

-- 1. public.currencies: read-only reference data (policy: currencies_select_authenticated)
GRANT SELECT ON TABLE public.currencies TO authenticated;

-- 2. public.profiles: read/create/update own profile; deletion cascades from auth.users
--    (policies: profiles_select_own, profiles_insert_own, profiles_update_own)
GRANT SELECT, INSERT, UPDATE ON TABLE public.profiles TO authenticated;

-- 3. User-owned financial tables: full CRUD gated by user_id RLS policies
--    (UPDATE on categories is also required for SELECT ... FOR SHARE in category validators)
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.categories,
    public.transactions,
    public.budgets
TO authenticated;

COMMIT;

-- ---------------------------------------------------------------------------
-- Read-Only Verification Queries (Check Resulting Grants)
-- ---------------------------------------------------------------------------
-- Expected: 0 rows for anon and PUBLIC; only exact least-privilege rows for authenticated:
--   budgets      -> DELETE, INSERT, SELECT, UPDATE (4)
--   categories   -> DELETE, INSERT, SELECT, UPDATE (4)
--   currencies   -> SELECT (1)
--   profiles     -> INSERT, SELECT, UPDATE (3)
--   transactions -> DELETE, INSERT, SELECT, UPDATE (4)
SELECT table_name, grantee, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
  AND table_name IN ('currencies', 'profiles', 'categories', 'transactions', 'budgets')
  AND grantee IN ('PUBLIC', 'anon', 'authenticated')
ORDER BY table_name, grantee, privilege_type;

-- Confirm no TRUNCATE, REFERENCES, or TRIGGER grants remain for PUBLIC, anon, or authenticated
SELECT table_name, grantee, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
  AND table_name IN ('currencies', 'profiles', 'categories', 'transactions', 'budgets')
  AND grantee IN ('PUBLIC', 'anon', 'authenticated')
  AND privilege_type IN ('TRUNCATE', 'REFERENCES', 'TRIGGER')
ORDER BY table_name, grantee, privilege_type;
