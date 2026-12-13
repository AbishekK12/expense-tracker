-- PaisaFlow Phase 1: Row Level Security (RLS) & Auth Profile Sync
-- Target: Supabase PostgreSQL (PostgreSQL >= 15)

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. Least-Privilege Grants
-- ---------------------------------------------------------------------------
REVOKE ALL ON TABLE
    public.currencies,
    public.profiles,
    public.categories,
    public.transactions,
    public.budgets
FROM PUBLIC, anon;

GRANT SELECT ON TABLE public.currencies TO authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.categories,
    public.transactions,
    public.budgets
TO authenticated;

-- ---------------------------------------------------------------------------
-- 2. Enable Row Level Security
-- ---------------------------------------------------------------------------
ALTER TABLE public.currencies   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles     ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.budgets      ENABLE ROW LEVEL SECURITY;

-- ---------------------------------------------------------------------------
-- 3. Policies: public.currencies (read-only reference data)
-- ---------------------------------------------------------------------------
CREATE POLICY currencies_select_authenticated
    ON public.currencies
    FOR SELECT
    TO authenticated
    USING (is_active = TRUE);

-- ---------------------------------------------------------------------------
-- 4. Policies: public.profiles
-- ---------------------------------------------------------------------------
CREATE POLICY profiles_select_own
    ON public.profiles
    FOR SELECT
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = id);

CREATE POLICY profiles_insert_own
    ON public.profiles
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() IS NOT NULL AND auth.uid() = id);

CREATE POLICY profiles_update_own
    ON public.profiles
    FOR UPDATE
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = id)
    WITH CHECK (auth.uid() IS NOT NULL AND auth.uid() = id);

-- ---------------------------------------------------------------------------
-- 5. Policies: public.categories
-- ---------------------------------------------------------------------------
CREATE POLICY categories_select_own
    ON public.categories
    FOR SELECT
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id);

CREATE POLICY categories_insert_own
    ON public.categories
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() IS NOT NULL AND auth.uid() = user_id);

CREATE POLICY categories_update_own
    ON public.categories
    FOR UPDATE
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id)
    WITH CHECK (auth.uid() IS NOT NULL AND auth.uid() = user_id);

CREATE POLICY categories_delete_own
    ON public.categories
    FOR DELETE
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id);

-- ---------------------------------------------------------------------------
-- 6. Policies: public.transactions
-- ---------------------------------------------------------------------------
CREATE POLICY transactions_select_own
    ON public.transactions
    FOR SELECT
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id);

CREATE POLICY transactions_insert_own
    ON public.transactions
    FOR INSERT
    TO authenticated
    WITH CHECK (
        auth.uid() IS NOT NULL
        AND auth.uid() = user_id
        AND (
            category_id IS NULL
            OR EXISTS (
                SELECT 1
                FROM public.categories AS c
                WHERE c.id = category_id
                  AND c.user_id = auth.uid()
                  AND c.kind IN (transaction_type, 'both')
            )
        )
    );

CREATE POLICY transactions_update_own
    ON public.transactions
    FOR UPDATE
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id)
    WITH CHECK (
        auth.uid() IS NOT NULL
        AND auth.uid() = user_id
        AND (
            category_id IS NULL
            OR EXISTS (
                SELECT 1
                FROM public.categories AS c
                WHERE c.id = category_id
                  AND c.user_id = auth.uid()
                  AND c.kind IN (transaction_type, 'both')
            )
        )
    );

CREATE POLICY transactions_delete_own
    ON public.transactions
    FOR DELETE
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id);

-- ---------------------------------------------------------------------------
-- 7. Policies: public.budgets
-- ---------------------------------------------------------------------------
CREATE POLICY budgets_select_own
    ON public.budgets
    FOR SELECT
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id);

CREATE POLICY budgets_insert_own
    ON public.budgets
    FOR INSERT
    TO authenticated
    WITH CHECK (
        auth.uid() IS NOT NULL
        AND auth.uid() = user_id
        AND (
            category_id IS NULL
            OR EXISTS (
                SELECT 1
                FROM public.categories AS c
                WHERE c.id = category_id
                  AND c.user_id = auth.uid()
                  AND c.kind IN ('expense', 'both')
            )
        )
    );

CREATE POLICY budgets_update_own
    ON public.budgets
    FOR UPDATE
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id)
    WITH CHECK (
        auth.uid() IS NOT NULL
        AND auth.uid() = user_id
        AND (
            category_id IS NULL
            OR EXISTS (
                SELECT 1
                FROM public.categories AS c
                WHERE c.id = category_id
                  AND c.user_id = auth.uid()
                  AND c.kind IN ('expense', 'both')
            )
        )
    );

CREATE POLICY budgets_delete_own
    ON public.budgets
    FOR DELETE
    TO authenticated
    USING (auth.uid() IS NOT NULL AND auth.uid() = user_id);

-- ---------------------------------------------------------------------------
-- 8. Secure auth.users -> public.profiles Synchronization
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_full_name VARCHAR(120);
BEGIN
    v_full_name := pg_catalog.left(
        COALESCE(
            NULLIF(pg_catalog.btrim(NEW.raw_user_meta_data ->> 'full_name'), ''),
            NULLIF(pg_catalog.btrim(NEW.raw_user_meta_data ->> 'name'), ''),
            ''
        ),
        120
    );

    INSERT INTO public.profiles (id, email, full_name)
    VALUES (NEW.id, NEW.email, v_full_name)
    ON CONFLICT (id) DO UPDATE
    SET email = EXCLUDED.email,
        full_name = CASE
            WHEN public.profiles.full_name = '' AND EXCLUDED.full_name <> ''
                THEN EXCLUDED.full_name
            ELSE public.profiles.full_name
        END,
        updated_at = pg_catalog.now();

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.handle_user_updated()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_full_name VARCHAR(120);
BEGIN
    IF OLD.email IS NOT DISTINCT FROM NEW.email
       AND OLD.raw_user_meta_data IS NOT DISTINCT FROM NEW.raw_user_meta_data THEN
        RETURN NEW;
    END IF;

    v_full_name := pg_catalog.left(
        COALESCE(
            NULLIF(pg_catalog.btrim(NEW.raw_user_meta_data ->> 'full_name'), ''),
            NULLIF(pg_catalog.btrim(NEW.raw_user_meta_data ->> 'name'), ''),
            ''
        ),
        120
    );

    INSERT INTO public.profiles (id, email, full_name)
    VALUES (NEW.id, NEW.email, v_full_name)
    ON CONFLICT (id) DO UPDATE
    SET email = EXCLUDED.email,
        full_name = CASE
            WHEN public.profiles.full_name = '' AND EXCLUDED.full_name <> ''
                THEN EXCLUDED.full_name
            ELSE public.profiles.full_name
        END,
        updated_at = pg_catalog.now();

    RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.handle_user_updated() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_user();

DROP TRIGGER IF EXISTS on_auth_user_updated ON auth.users;
CREATE TRIGGER on_auth_user_updated
    AFTER UPDATE OF email, raw_user_meta_data ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_user_updated();

-- Idempotent backfill for any pre-existing auth.users rows
INSERT INTO public.profiles (id, email, full_name)
SELECT
    u.id,
    u.email,
    pg_catalog.left(
        COALESCE(
            NULLIF(pg_catalog.btrim(u.raw_user_meta_data ->> 'full_name'), ''),
            NULLIF(pg_catalog.btrim(u.raw_user_meta_data ->> 'name'), ''),
            ''
        ),
        120
    )
FROM auth.users AS u
ON CONFLICT (id) DO NOTHING;

COMMIT;
