-- PaisaFlow Development-Only Synthetic Seed Data
-- WARNING: Never run against production. Contains synthetic mock data only.
-- No real user credentials or personal financial records are included.

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. Synthetic Development User (auth.users + public.profiles)
-- ---------------------------------------------------------------------------
INSERT INTO auth.users (
    id,
    instance_id,
    aud,
    role,
    email,
    encrypted_password,
    email_confirmed_at,
    raw_app_meta_data,
    raw_user_meta_data,
    created_at,
    updated_at,
    is_sso_user
)
VALUES (
    '00000000-0000-4000-8000-000000000001'::uuid,
    '00000000-0000-0000-0000-000000000000'::uuid,
    'authenticated',
    'authenticated',
    'demo.user@paisaflow.example',
    '',
    now(),
    '{"provider": "email", "providers": ["email"]}'::jsonb,
    '{"full_name": "PaisaFlow Demo User"}'::jsonb,
    now(),
    now(),
    FALSE
)
ON CONFLICT (id) DO NOTHING;

-- Ensure profile exists even if auth.users trigger is bypassed in a custom harness
INSERT INTO public.profiles (id, email, full_name, default_currency, locale)
VALUES (
    '00000000-0000-4000-8000-000000000001'::uuid,
    'demo.user@paisaflow.example',
    'PaisaFlow Demo User',
    'INR',
    'en-IN'
)
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- 2. Synthetic Categories
-- ---------------------------------------------------------------------------
INSERT INTO public.categories (id, user_id, name, kind, color, is_archived)
VALUES
    ('11111111-1111-4111-8111-000000000001'::uuid, '00000000-0000-4000-8000-000000000001'::uuid, 'Groceries', 'expense', '#19b88a', FALSE),
    ('11111111-1111-4111-8111-000000000002'::uuid, '00000000-0000-4000-8000-000000000001'::uuid, 'Housing',   'expense', '#6c63ff', FALSE),
    ('11111111-1111-4111-8111-000000000003'::uuid, '00000000-0000-4000-8000-000000000001'::uuid, 'Transport', 'expense', '#3ba5d9', FALSE),
    ('11111111-1111-4111-8111-000000000004'::uuid, '00000000-0000-4000-8000-000000000001'::uuid, 'Salary',    'income',  '#18b889', FALSE),
    ('11111111-1111-4111-8111-000000000005'::uuid, '00000000-0000-4000-8000-000000000001'::uuid, 'Freelance', 'income',  '#f5a524', FALSE),
    ('11111111-1111-4111-8111-000000000006'::uuid, '00000000-0000-4000-8000-000000000001'::uuid, 'Adjustments', 'both',  '#9b7bea', FALSE)
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- 3. Synthetic Transactions (Expenses & Income)
-- ---------------------------------------------------------------------------
INSERT INTO public.transactions (
    id, user_id, category_id, transaction_type, description,
    category_name, amount, currency, transaction_date
)
VALUES
    (
        '22222222-2222-4222-8222-000000000001'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000004'::uuid,
        'income',
        'Synthetic Monthly Salary',
        'Salary',
        65000.00,
        'INR',
        DATE '2026-12-01'
    ),
    (
        '22222222-2222-4222-8222-000000000002'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000002'::uuid,
        'expense',
        'Synthetic Apartment Rent',
        'Housing',
        18000.00,
        'INR',
        DATE '2026-12-02'
    ),
    (
        '22222222-2222-4222-8222-000000000003'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000001'::uuid,
        'expense',
        'Synthetic Weekly Groceries',
        'Groceries',
        2450.50,
        'INR',
        DATE '2026-12-05'
    ),
    (
        '22222222-2222-4222-8222-000000000004'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000003'::uuid,
        'expense',
        'Synthetic Metro Pass',
        'Transport',
        900.00,
        'INR',
        DATE '2026-12-06'
    ),
    (
        '22222222-2222-4222-8222-000000000005'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000005'::uuid,
        'income',
        'Synthetic UI Consulting Milestone',
        'Freelance',
        12500.00,
        'INR',
        DATE '2026-12-10'
    )
ON CONFLICT (id) DO NOTHING;

-- ---------------------------------------------------------------------------
-- 4. Synthetic Budgets
-- ---------------------------------------------------------------------------
INSERT INTO public.budgets (
    id, user_id, category_id, category_name, budget_month, amount, currency
)
VALUES
    (
        '33333333-3333-4333-8333-000000000001'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000001'::uuid,
        'Groceries',
        DATE '2026-12-01',
        8000.00,
        'INR'
    ),
    (
        '33333333-3333-4333-8333-000000000002'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000002'::uuid,
        'Housing',
        DATE '2026-12-01',
        18000.00,
        'INR'
    ),
    (
        '33333333-3333-4333-8333-000000000003'::uuid,
        '00000000-0000-4000-8000-000000000001'::uuid,
        '11111111-1111-4111-8111-000000000003'::uuid,
        'Transport',
        DATE '2026-12-01',
        2500.00,
        'INR'
    )
ON CONFLICT (id) DO NOTHING;

COMMIT;
