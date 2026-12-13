-- PaisaFlow Phase 1: Initial Database Schema
-- Target: Supabase PostgreSQL (PostgreSQL >= 15)
-- Notes:
--   - Uses PostgreSQL 15+ column-specific ON DELETE SET NULL (category_id).
--   - Uses NUMERIC(18, 4) with strict ISO 4217 currency validation (no silent default).
--   - Preserves backward compatibility with separate /api/expenses and /api/income APIs.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------------------------
-- 1. Supported ISO 4217 Currencies (Reference Table + Immutable Validator)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.currencies (
    code        CHAR(3) PRIMARY KEY,
    name        VARCHAR(80) NOT NULL,
    symbol      VARCHAR(8) NOT NULL,
    minor_unit  SMALLINT NOT NULL,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_currencies_code_iso CHECK (code ~ '^[A-Z]{3}$'),
    CONSTRAINT chk_currencies_minor_unit CHECK (minor_unit IN (0, 2, 3))
);

INSERT INTO public.currencies (code, name, symbol, minor_unit)
VALUES
    -- 0-decimal currencies
    ('BIF', 'Burundian Franc', 'FBu', 0),
    ('CLP', 'Chilean Peso', '$', 0),
    ('DJF', 'Djiboutian Franc', 'Fdj', 0),
    ('GNF', 'Guinean Franc', 'FG', 0),
    ('IDR', 'Indonesian Rupiah', 'Rp', 2),
    ('ISK', 'Icelandic Krona', 'kr', 0),
    ('JPY', 'Japanese Yen', '¥', 0),
    ('KMF', 'Comorian Franc', 'CF', 0),
    ('KRW', 'South Korean Won', '₩', 0),
    ('PYG', 'Paraguayan Guarani', '₲', 0),
    ('RWF', 'Rwandan Franc', 'FRw', 0),
    ('UGX', 'Ugandan Shilling', 'USh', 0),
    ('VND', 'Vietnamese Dong', '₫', 0),
    ('VUV', 'Vanuatu Vatu', 'VT', 0),
    ('XAF', 'Central African CFA Franc', 'FCFA', 0),
    ('XOF', 'West African CFA Franc', 'CFA', 0),
    ('XPF', 'CFP Franc', '₣', 0),
    -- 3-decimal currencies
    ('BHD', 'Bahraini Dinar', 'BD', 3),
    ('IQD', 'Iraqi Dinar', 'IQD', 3),
    ('JOD', 'Jordanian Dinar', 'JD', 3),
    ('KWD', 'Kuwaiti Dinar', 'KD', 3),
    ('LYD', 'Libyan Dinar', 'LD', 3),
    ('OMR', 'Omani Rial', 'OMR', 3),
    ('TND', 'Tunisian Dinar', 'DT', 3),
    -- 2-decimal currencies (including default INR)
    ('INR', 'Indian Rupee', '₹', 2),
    ('USD', 'US Dollar', '$', 2),
    ('EUR', 'Euro', '€', 2),
    ('GBP', 'British Pound Sterling', '£', 2),
    ('AED', 'UAE Dirham', 'AED', 2),
    ('AFN', 'Afghan Afghani', '؋', 2),
    ('ALL', 'Albanian Lek', 'L', 2),
    ('AMD', 'Armenian Dram', '֏', 2),
    ('ANG', 'Netherlands Antillean Guilder', 'ƒ', 2),
    ('AOA', 'Angolan Kwanza', 'Kz', 2),
    ('ARS', 'Argentine Peso', '$', 2),
    ('AUD', 'Australian Dollar', 'A$', 2),
    ('AWG', 'Aruban Florin', 'ƒ', 2),
    ('AZN', 'Azerbaijani Manat', '₼', 2),
    ('BAM', 'Bosnia-Herzegovina Convertible Mark', 'KM', 2),
    ('BBD', 'Barbadian Dollar', '$', 2),
    ('BDT', 'Bangladeshi Taka', '৳', 2),
    ('BGN', 'Bulgarian Lev', 'лв', 2),
    ('BMD', 'Bermudian Dollar', '$', 2),
    ('BND', 'Brunei Dollar', 'B$', 2),
    ('BOB', 'Bolivian Boliviano', 'Bs.', 2),
    ('BRL', 'Brazilian Real', 'R$', 2),
    ('BSD', 'Bahamian Dollar', '$', 2),
    ('BTN', 'Bhutanese Ngultrum', 'Nu.', 2),
    ('BWP', 'Botswana Pula', 'P', 2),
    ('BYN', 'Belarusian Ruble', 'Br', 2),
    ('BZD', 'Belize Dollar', 'BZ$', 2),
    ('CAD', 'Canadian Dollar', 'C$', 2),
    ('CDF', 'Congolese Franc', 'FC', 2),
    ('CHF', 'Swiss Franc', 'CHF', 2),
    ('CNY', 'Chinese Yuan', '¥', 2),
    ('COP', 'Colombian Peso', '$', 2),
    ('CRC', 'Costa Rican Colon', '₡', 2),
    ('CUP', 'Cuban Peso', '$', 2),
    ('CVE', 'Cape Verdean Escudo', '$', 2),
    ('CZK', 'Czech Koruna', 'Kč', 2),
    ('DKK', 'Danish Krone', 'kr', 2),
    ('DOP', 'Dominican Peso', 'RD$', 2),
    ('DZD', 'Algerian Dinar', 'DA', 2),
    ('EGP', 'Egyptian Pound', 'E£', 2),
    ('ERN', 'Eritrean Nakfa', 'Nfk', 2),
    ('ETB', 'Ethiopian Birr', 'Br', 2),
    ('FJD', 'Fijian Dollar', 'FJ$', 2),
    ('FKP', 'Falkland Islands Pound', '£', 2),
    ('GEL', 'Georgian Lari', '₾', 2),
    ('GHS', 'Ghanaian Cedi', '₵', 2),
    ('GIP', 'Gibraltar Pound', '£', 2),
    ('GMD', 'Gambian Dalasi', 'D', 2),
    ('GTQ', 'Guatemalan Quetzal', 'Q', 2),
    ('GYD', 'Guyanese Dollar', '$', 2),
    ('HKD', 'Hong Kong Dollar', 'HK$', 2),
    ('HNL', 'Honduran Lempira', 'L', 2),
    ('HTG', 'Haitian Gourde', 'G', 2),
    ('HUF', 'Hungarian Forint', 'Ft', 2),
    ('ILS', 'Israeli New Shekel', '₪', 2),
    ('IRR', 'Iranian Rial', '﷼', 2),
    ('JMD', 'Jamaican Dollar', 'J$', 2),
    ('KES', 'Kenyan Shilling', 'KSh', 2),
    ('KGS', 'Kyrgyzstani Som', 'с', 2),
    ('KHR', 'Cambodian Riel', '៛', 2),
    ('KYD', 'Cayman Islands Dollar', '$', 2),
    ('KZT', 'Kazakhstani Tenge', '₸', 2),
    ('LAK', 'Lao Kip', '₭', 2),
    ('LBP', 'Lebanese Pound', 'L£', 2),
    ('LKR', 'Sri Lankan Rupee', 'Rs', 2),
    ('LRD', 'Liberian Dollar', '$', 2),
    ('LSL', 'Lesotho Loti', 'L', 2),
    ('MAD', 'Moroccan Dirham', 'MAD', 2),
    ('MDL', 'Moldovan Leu', 'L', 2),
    ('MGA', 'Malagasy Ariary', 'Ar', 2),
    ('MKD', 'Macedonian Denar', 'ден', 2),
    ('MMK', 'Myanmar Kyat', 'K', 2),
    ('MNT', 'Mongolian Tugrik', '₮', 2),
    ('MOP', 'Macanese Pataca', 'MOP$', 2),
    ('MRU', 'Mauritanian Ouguiya', 'UM', 2),
    ('MUR', 'Mauritian Rupee', '₨', 2),
    ('MVR', 'Maldivian Rufiyaa', 'Rf', 2),
    ('MWK', 'Malawian Kwacha', 'MK', 2),
    ('MXN', 'Mexican Peso', '$', 2),
    ('MYR', 'Malaysian Ringgit', 'RM', 2),
    ('MZN', 'Mozambican Metical', 'MT', 2),
    ('NAD', 'Namibian Dollar', '$', 2),
    ('NGN', 'Nigerian Naira', '₦', 2),
    ('NIO', 'Nicaraguan Cordoba', 'C$', 2),
    ('NOK', 'Norwegian Krone', 'kr', 2),
    ('NPR', 'Nepalese Rupee', 'Rs', 2),
    ('NZD', 'New Zealand Dollar', 'NZ$', 2),
    ('PAB', 'Panamanian Balboa', 'B/.', 2),
    ('PEN', 'Peruvian Sol', 'S/', 2),
    ('PGK', 'Papua New Guinean Kina', 'K', 2),
    ('PHP', 'Philippine Peso', '₱', 2),
    ('PKR', 'Pakistani Rupee', 'Rs', 2),
    ('PLN', 'Polish Zloty', 'zł', 2),
    ('QAR', 'Qatari Riyal', 'QR', 2),
    ('RON', 'Romanian Leu', 'lei', 2),
    ('RSD', 'Serbian Dinar', 'din', 2),
    ('RUB', 'Russian Ruble', '₽', 2),
    ('SAR', 'Saudi Riyal', 'SR', 2),
    ('SBD', 'Solomon Islands Dollar', '$', 2),
    ('SCR', 'Seychellois Rupee', 'SR', 2),
    ('SDG', 'Sudanese Pound', 'SDG', 2),
    ('SEK', 'Swedish Krona', 'kr', 2),
    ('SGD', 'Singapore Dollar', 'S$', 2),
    ('SHP', 'Saint Helena Pound', '£', 2),
    ('SLE', 'Sierra Leonean Leone', 'Le', 2),
    ('SOS', 'Somali Shilling', 'Sh', 2),
    ('SRD', 'Surinamese Dollar', '$', 2),
    ('SSP', 'South Sudanese Pound', 'SSP', 2),
    ('STN', 'Sao Tome and Principe Dobra', 'Db', 2),
    ('SVC', 'Salvadoran Colon', '$', 2),
    ('SYP', 'Syrian Pound', '£S', 2),
    ('SZL', 'Swazi Lilangeni', 'E', 2),
    ('THB', 'Thai Baht', '฿', 2),
    ('TJS', 'Tajikistani Somoni', 'SM', 2),
    ('TMT', 'Turkmenistani Manat', 'T', 2),
    ('TOP', 'Tongan Paanga', 'T$', 2),
    ('TRY', 'Turkish Lira', '₺', 2),
    ('TTD', 'Trinidad and Tobago Dollar', 'TT$', 2),
    ('TWD', 'New Taiwan Dollar', 'NT$', 2),
    ('TZS', 'Tanzanian Shilling', 'TSh', 2),
    ('UAH', 'Ukrainian Hryvnia', '₴', 2),
    ('UYU', 'Uruguayan Peso', '$U', 2),
    ('UZS', 'Uzbekistani Som', 'so''m', 2),
    ('VES', 'Venezuelan Bolivar', 'Bs.S', 2),
    ('WST', 'Samoan Tala', 'WS$', 2),
    ('XCD', 'East Caribbean Dollar', 'EC$', 2),
    ('YER', 'Yemeni Rial', '﷼', 2),
    ('ZAR', 'South African Rand', 'R', 2),
    ('ZMW', 'Zambian Kwacha', 'ZK', 2),
    ('ZWL', 'Zimbabwean Dollar', 'Z$', 2)
ON CONFLICT (code) DO NOTHING;

-- Immutable ISO 4217 minor-unit lookup for CHECK constraints.
-- Returns NULL for unsupported currency codes (never silently defaults to 2).
CREATE OR REPLACE FUNCTION public.currency_minor_unit(p_currency CHAR(3))
RETURNS SMALLINT
LANGUAGE sql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
    SELECT CASE p_currency
        WHEN 'BIF' THEN 0::smallint
        WHEN 'CLP' THEN 0::smallint
        WHEN 'DJF' THEN 0::smallint
        WHEN 'GNF' THEN 0::smallint
        WHEN 'IDR' THEN 2::smallint
        WHEN 'ISK' THEN 0::smallint
        WHEN 'JPY' THEN 0::smallint
        WHEN 'KMF' THEN 0::smallint
        WHEN 'KRW' THEN 0::smallint
        WHEN 'PYG' THEN 0::smallint
        WHEN 'RWF' THEN 0::smallint
        WHEN 'UGX' THEN 0::smallint
        WHEN 'VND' THEN 0::smallint
        WHEN 'VUV' THEN 0::smallint
        WHEN 'XAF' THEN 0::smallint
        WHEN 'XOF' THEN 0::smallint
        WHEN 'XPF' THEN 0::smallint
        WHEN 'BHD' THEN 3::smallint
        WHEN 'IQD' THEN 3::smallint
        WHEN 'JOD' THEN 3::smallint
        WHEN 'KWD' THEN 3::smallint
        WHEN 'LYD' THEN 3::smallint
        WHEN 'OMR' THEN 3::smallint
        WHEN 'TND' THEN 3::smallint
        WHEN 'INR' THEN 2::smallint
        WHEN 'USD' THEN 2::smallint
        WHEN 'EUR' THEN 2::smallint
        WHEN 'GBP' THEN 2::smallint
        WHEN 'AED' THEN 2::smallint
        WHEN 'AFN' THEN 2::smallint
        WHEN 'ALL' THEN 2::smallint
        WHEN 'AMD' THEN 2::smallint
        WHEN 'ANG' THEN 2::smallint
        WHEN 'AOA' THEN 2::smallint
        WHEN 'ARS' THEN 2::smallint
        WHEN 'AUD' THEN 2::smallint
        WHEN 'AWG' THEN 2::smallint
        WHEN 'AZN' THEN 2::smallint
        WHEN 'BAM' THEN 2::smallint
        WHEN 'BBD' THEN 2::smallint
        WHEN 'BDT' THEN 2::smallint
        WHEN 'BGN' THEN 2::smallint
        WHEN 'BMD' THEN 2::smallint
        WHEN 'BND' THEN 2::smallint
        WHEN 'BOB' THEN 2::smallint
        WHEN 'BRL' THEN 2::smallint
        WHEN 'BSD' THEN 2::smallint
        WHEN 'BTN' THEN 2::smallint
        WHEN 'BWP' THEN 2::smallint
        WHEN 'BYN' THEN 2::smallint
        WHEN 'BZD' THEN 2::smallint
        WHEN 'CAD' THEN 2::smallint
        WHEN 'CDF' THEN 2::smallint
        WHEN 'CHF' THEN 2::smallint
        WHEN 'CNY' THEN 2::smallint
        WHEN 'COP' THEN 2::smallint
        WHEN 'CRC' THEN 2::smallint
        WHEN 'CUP' THEN 2::smallint
        WHEN 'CVE' THEN 2::smallint
        WHEN 'CZK' THEN 2::smallint
        WHEN 'DKK' THEN 2::smallint
        WHEN 'DOP' THEN 2::smallint
        WHEN 'DZD' THEN 2::smallint
        WHEN 'EGP' THEN 2::smallint
        WHEN 'ERN' THEN 2::smallint
        WHEN 'ETB' THEN 2::smallint
        WHEN 'FJD' THEN 2::smallint
        WHEN 'FKP' THEN 2::smallint
        WHEN 'GEL' THEN 2::smallint
        WHEN 'GHS' THEN 2::smallint
        WHEN 'GIP' THEN 2::smallint
        WHEN 'GMD' THEN 2::smallint
        WHEN 'GTQ' THEN 2::smallint
        WHEN 'GYD' THEN 2::smallint
        WHEN 'HKD' THEN 2::smallint
        WHEN 'HNL' THEN 2::smallint
        WHEN 'HTG' THEN 2::smallint
        WHEN 'HUF' THEN 2::smallint
        WHEN 'ILS' THEN 2::smallint
        WHEN 'IRR' THEN 2::smallint
        WHEN 'JMD' THEN 2::smallint
        WHEN 'KES' THEN 2::smallint
        WHEN 'KGS' THEN 2::smallint
        WHEN 'KHR' THEN 2::smallint
        WHEN 'KYD' THEN 2::smallint
        WHEN 'KZT' THEN 2::smallint
        WHEN 'LAK' THEN 2::smallint
        WHEN 'LBP' THEN 2::smallint
        WHEN 'LKR' THEN 2::smallint
        WHEN 'LRD' THEN 2::smallint
        WHEN 'LSL' THEN 2::smallint
        WHEN 'MAD' THEN 2::smallint
        WHEN 'MDL' THEN 2::smallint
        WHEN 'MGA' THEN 2::smallint
        WHEN 'MKD' THEN 2::smallint
        WHEN 'MMK' THEN 2::smallint
        WHEN 'MNT' THEN 2::smallint
        WHEN 'MOP' THEN 2::smallint
        WHEN 'MRU' THEN 2::smallint
        WHEN 'MUR' THEN 2::smallint
        WHEN 'MVR' THEN 2::smallint
        WHEN 'MWK' THEN 2::smallint
        WHEN 'MXN' THEN 2::smallint
        WHEN 'MYR' THEN 2::smallint
        WHEN 'MZN' THEN 2::smallint
        WHEN 'NAD' THEN 2::smallint
        WHEN 'NGN' THEN 2::smallint
        WHEN 'NIO' THEN 2::smallint
        WHEN 'NOK' THEN 2::smallint
        WHEN 'NPR' THEN 2::smallint
        WHEN 'NZD' THEN 2::smallint
        WHEN 'PAB' THEN 2::smallint
        WHEN 'PEN' THEN 2::smallint
        WHEN 'PGK' THEN 2::smallint
        WHEN 'PHP' THEN 2::smallint
        WHEN 'PKR' THEN 2::smallint
        WHEN 'PLN' THEN 2::smallint
        WHEN 'QAR' THEN 2::smallint
        WHEN 'RON' THEN 2::smallint
        WHEN 'RSD' THEN 2::smallint
        WHEN 'RUB' THEN 2::smallint
        WHEN 'SAR' THEN 2::smallint
        WHEN 'SBD' THEN 2::smallint
        WHEN 'SCR' THEN 2::smallint
        WHEN 'SDG' THEN 2::smallint
        WHEN 'SEK' THEN 2::smallint
        WHEN 'SGD' THEN 2::smallint
        WHEN 'SHP' THEN 2::smallint
        WHEN 'SLE' THEN 2::smallint
        WHEN 'SOS' THEN 2::smallint
        WHEN 'SRD' THEN 2::smallint
        WHEN 'SSP' THEN 2::smallint
        WHEN 'STN' THEN 2::smallint
        WHEN 'SVC' THEN 2::smallint
        WHEN 'SYP' THEN 2::smallint
        WHEN 'SZL' THEN 2::smallint
        WHEN 'THB' THEN 2::smallint
        WHEN 'TJS' THEN 2::smallint
        WHEN 'TMT' THEN 2::smallint
        WHEN 'TOP' THEN 2::smallint
        WHEN 'TRY' THEN 2::smallint
        WHEN 'TTD' THEN 2::smallint
        WHEN 'TWD' THEN 2::smallint
        WHEN 'TZS' THEN 2::smallint
        WHEN 'UAH' THEN 2::smallint
        WHEN 'UYU' THEN 2::smallint
        WHEN 'UZS' THEN 2::smallint
        WHEN 'VES' THEN 2::smallint
        WHEN 'WST' THEN 2::smallint
        WHEN 'XCD' THEN 2::smallint
        WHEN 'YER' THEN 2::smallint
        WHEN 'ZAR' THEN 2::smallint
        WHEN 'ZMW' THEN 2::smallint
        WHEN 'ZWL' THEN 2::smallint
        ELSE NULL::smallint
    END;
$$;

-- ---------------------------------------------------------------------------
-- 2. Shared Trigger Utility: updated_at
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    NEW.updated_at := pg_catalog.now();
    RETURN NEW;
END;
$$;

-- ---------------------------------------------------------------------------
-- 3. Core Table: public.profiles
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
    id                UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email             VARCHAR(255) NULL,
    full_name         VARCHAR(120) NOT NULL DEFAULT '',
    default_currency  CHAR(3) NOT NULL DEFAULT 'INR' REFERENCES public.currencies(code),
    locale            VARCHAR(16) NOT NULL DEFAULT 'en-IN',
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at        TIMESTAMPTZ NULL,
    CONSTRAINT chk_profiles_default_currency_supported CHECK (
        public.currency_minor_unit(default_currency) IS NOT NULL
    )
);

CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ---------------------------------------------------------------------------
-- 4. Core Table: public.categories
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.categories (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    name         VARCHAR(80) NOT NULL,
    kind         VARCHAR(10) NOT NULL DEFAULT 'expense',
    color        CHAR(7) NOT NULL DEFAULT '#64748b',
    is_archived  BOOLEAN NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_categories_name_non_empty CHECK (char_length(btrim(name)) > 0),
    CONSTRAINT chk_categories_kind CHECK (kind IN ('expense', 'income', 'both')),
    CONSTRAINT chk_categories_color_hex CHECK (color ~ '^#[0-9A-Fa-f]{6}$'),
    CONSTRAINT uq_categories_id_user UNIQUE (id, user_id)
);

-- Disjoint-slot partial unique indexes prevent ambiguous resolution between
-- 'expense'/'income' and 'both' for the same active category name per user.
CREATE UNIQUE INDEX uq_categories_user_name_expense_slot
    ON public.categories (user_id, lower(btrim(name)))
    WHERE is_archived = FALSE AND kind IN ('expense', 'both');

CREATE UNIQUE INDEX uq_categories_user_name_income_slot
    ON public.categories (user_id, lower(btrim(name)))
    WHERE is_archived = FALSE AND kind IN ('income', 'both');

CREATE INDEX idx_categories_user_kind
    ON public.categories (user_id, kind)
    WHERE is_archived = FALSE;

CREATE TRIGGER trg_categories_updated_at
    BEFORE UPDATE ON public.categories
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ---------------------------------------------------------------------------
-- 5. Core Table: public.transactions (Unified Expense & Income Ledger)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.transactions (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    category_id       UUID NULL,
    transaction_type  VARCHAR(10) NOT NULL,
    description       VARCHAR(200) NOT NULL,
    category_name     VARCHAR(80) NOT NULL,
    amount            NUMERIC(18, 4) NOT NULL,
    currency          CHAR(3) NOT NULL DEFAULT 'INR' REFERENCES public.currencies(code),
    transaction_date  DATE NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at        TIMESTAMPTZ NULL,
    CONSTRAINT chk_transactions_type CHECK (transaction_type IN ('expense', 'income')),
    CONSTRAINT chk_transactions_description_non_empty CHECK (char_length(btrim(description)) > 0),
    CONSTRAINT chk_transactions_category_name_non_empty CHECK (char_length(btrim(category_name)) > 0),
    CONSTRAINT chk_transactions_amount_currency_scale CHECK (
        public.currency_minor_unit(currency) IS NOT NULL
        AND amount > 0
        AND amount = round(amount, public.currency_minor_unit(currency))
    ),
    -- PostgreSQL 15+ column-list ON DELETE SET NULL preserves user_id (NOT NULL).
    CONSTRAINT fk_transactions_category_owner
        FOREIGN KEY (category_id, user_id)
        REFERENCES public.categories (id, user_id)
        ON DELETE SET NULL (category_id)
);

CREATE INDEX idx_transactions_user_type_date
    ON public.transactions (user_id, transaction_type, transaction_date DESC, id DESC)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_transactions_user_date
    ON public.transactions (user_id, transaction_date DESC, id DESC)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_transactions_user_cat_currency_date
    ON public.transactions (user_id, lower(btrim(category_name)), currency, transaction_date)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_transactions_category_id
    ON public.transactions (category_id)
    WHERE category_id IS NOT NULL;

CREATE TRIGGER trg_transactions_updated_at
    BEFORE UPDATE ON public.transactions
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ---------------------------------------------------------------------------
-- 6. Core Table: public.budgets
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.budgets (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    category_id    UUID NULL,
    category_name  VARCHAR(80) NOT NULL,
    budget_month   DATE NOT NULL,
    amount         NUMERIC(18, 4) NOT NULL,
    currency       CHAR(3) NOT NULL DEFAULT 'INR' REFERENCES public.currencies(code),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at     TIMESTAMPTZ NULL,
    CONSTRAINT chk_budgets_category_name_non_empty CHECK (char_length(btrim(category_name)) > 0),
    CONSTRAINT chk_budgets_month_first_day CHECK (EXTRACT(DAY FROM budget_month) = 1),
    CONSTRAINT chk_budgets_amount_currency_scale CHECK (
        public.currency_minor_unit(currency) IS NOT NULL
        AND amount > 0
        AND amount = round(amount, public.currency_minor_unit(currency))
    ),
    CONSTRAINT fk_budgets_category_owner
        FOREIGN KEY (category_id, user_id)
        REFERENCES public.categories (id, user_id)
        ON DELETE SET NULL (category_id)
);

CREATE UNIQUE INDEX uq_budgets_user_cat_month_currency
    ON public.budgets (user_id, lower(btrim(category_name)), budget_month, currency)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_budgets_user_month
    ON public.budgets (user_id, budget_month)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_budgets_category_id
    ON public.budgets (category_id)
    WHERE category_id IS NOT NULL;

CREATE TRIGGER trg_budgets_updated_at
    BEFORE UPDATE ON public.budgets
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

-- ---------------------------------------------------------------------------
-- 7. Category Compatibility & Archival Guards
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.validate_transaction_category()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    v_cat_user_id  UUID;
    v_cat_kind     VARCHAR(10);
    v_is_archived  BOOLEAN;
BEGIN
    IF NEW.category_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT c.user_id, c.kind, c.is_archived
    INTO v_cat_user_id, v_cat_kind, v_is_archived
    FROM public.categories AS c
    WHERE c.id = NEW.category_id
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Referenced category (%) does not exist.', NEW.category_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    IF v_cat_user_id <> NEW.user_id THEN
        RAISE EXCEPTION 'Category (%) does not belong to user (%).', NEW.category_id, NEW.user_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    IF v_cat_kind NOT IN (NEW.transaction_type, 'both') THEN
        RAISE EXCEPTION 'Category kind (%) is incompatible with transaction_type (%).', v_cat_kind, NEW.transaction_type
            USING ERRCODE = 'check_violation';
    END IF;

    IF (TG_OP = 'INSERT' OR NEW.category_id IS DISTINCT FROM OLD.category_id) AND v_is_archived THEN
        RAISE EXCEPTION 'Archived category (%) cannot be selected for new or reassigned transactions.', NEW.category_id
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_transactions_validate_category
    BEFORE INSERT OR UPDATE ON public.transactions
    FOR EACH ROW
    EXECUTE FUNCTION public.validate_transaction_category();

CREATE OR REPLACE FUNCTION public.validate_budget_category()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    v_cat_user_id  UUID;
    v_cat_kind     VARCHAR(10);
    v_is_archived  BOOLEAN;
BEGIN
    IF NEW.category_id IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT c.user_id, c.kind, c.is_archived
    INTO v_cat_user_id, v_cat_kind, v_is_archived
    FROM public.categories AS c
    WHERE c.id = NEW.category_id
    FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Referenced category (%) does not exist.', NEW.category_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    IF v_cat_user_id <> NEW.user_id THEN
        RAISE EXCEPTION 'Category (%) does not belong to user (%).', NEW.category_id, NEW.user_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    IF v_cat_kind NOT IN ('expense', 'both') THEN
        RAISE EXCEPTION 'Budget category kind (%) must be expense or both.', v_cat_kind
            USING ERRCODE = 'check_violation';
    END IF;

    IF (TG_OP = 'INSERT' OR NEW.category_id IS DISTINCT FROM OLD.category_id) AND v_is_archived THEN
        RAISE EXCEPTION 'Archived category (%) cannot be selected for new or reassigned budgets.', NEW.category_id
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_budgets_validate_category
    BEFORE INSERT OR UPDATE ON public.budgets
    FOR EACH ROW
    EXECUTE FUNCTION public.validate_budget_category();

-- Prevent narrowing/changing categories.kind if any linked transactions
-- (active or soft-deleted) or budgets would become incompatible.
-- Runs as SECURITY INVOKER (no cross-user bypass); paired with FOR SHARE in
-- transaction/budget validators to prevent concurrent READ COMMITTED write skew.
CREATE OR REPLACE FUNCTION public.validate_category_kind_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    IF NEW.kind IS NOT DISTINCT FROM OLD.kind OR NEW.kind = 'both' THEN
        RETURN NEW;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.transactions AS t
        WHERE t.category_id = NEW.id
          AND t.user_id = NEW.user_id
          AND t.transaction_type NOT IN (NEW.kind, 'both')
    ) THEN
        RAISE EXCEPTION 'Cannot change category (%) kind to % because linked transactions exist with an incompatible type.', NEW.id, NEW.kind
            USING ERRCODE = 'check_violation';
    END IF;

    IF NEW.kind NOT IN ('expense', 'both')
       AND EXISTS (
           SELECT 1
           FROM public.budgets AS b
           WHERE b.category_id = NEW.id
             AND b.user_id = NEW.user_id
       ) THEN
        RAISE EXCEPTION 'Cannot change category (%) kind to % because linked budgets require expense or both.', NEW.id, NEW.kind
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_categories_validate_kind_change
    BEFORE UPDATE OF kind ON public.categories
    FOR EACH ROW
    EXECUTE FUNCTION public.validate_category_kind_change();

COMMIT;
