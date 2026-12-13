from dataclasses import dataclass, field
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ENV_FILE = PROJECT_ROOT / "backend" / ".env"
DATA_DIR = PROJECT_ROOT / "data"
EXPENSES_FILE = DATA_DIR / "expenses.json"
INCOME_FILE = DATA_DIR / "income.json"
CATEGORIES_FILE = DATA_DIR / "categories.json"
BUDGETS_FILE = DATA_DIR / "budgets.json"
CURRENCY_CODE = "INR"
CURRENCY_SYMBOL = "₹"

_VALID_POOL_MODES = {"auto", "session", "transaction"}


def load_backend_env() -> None:
    """Load environment variables from backend/.env without overriding process env."""
    if BACKEND_ENV_FILE.exists():
        load_dotenv(dotenv_path=BACKEND_ENV_FILE, override=False)


def _read_int_env(name: str, default: int, *, minimum: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer.") from exc
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}.")
    return value


@dataclass(frozen=True)
class DatabaseSettings:
    """PostgreSQL and SQLAlchemy pooler configuration."""

    database_url: str | None = field(repr=False)
    pool_mode: str = "auto"
    pool_size: int = 5
    max_overflow: int = 5
    pool_timeout: int = 30
    pool_recycle: int = 1800


@dataclass(frozen=True)
class AuthSettings:
    """Supabase Auth JWT verification configuration."""

    supabase_url: str | None = None
    jwks_url: str | None = None
    jwt_issuer: str | None = None
    jwt_audience: str = "authenticated"
    jwt_secret: str | None = field(default=None, repr=False)
    jwt_leeway_seconds: int = 10


def get_database_url() -> str | None:
    """Return DATABASE_URL loaded from backend/.env or the environment, if set."""
    load_backend_env()
    value = os.getenv("DATABASE_URL", "").strip()
    return value or None


def get_database_settings() -> DatabaseSettings:
    """Return validated SQLAlchemy database and pooler settings."""
    database_url = get_database_url()
    pool_mode = (os.getenv("DB_POOL_MODE", "auto").strip().lower()) or "auto"
    if pool_mode not in _VALID_POOL_MODES:
        raise ValueError(
            f"Unsupported DB_POOL_MODE '{pool_mode}'. Expected one of {sorted(_VALID_POOL_MODES)}."
        )
    return DatabaseSettings(
        database_url=database_url,
        pool_mode=pool_mode,
        pool_size=_read_int_env("DB_POOL_SIZE", 5, minimum=1),
        max_overflow=_read_int_env("DB_MAX_OVERFLOW", 5, minimum=0),
        pool_timeout=_read_int_env("DB_POOL_TIMEOUT", 30, minimum=1),
        pool_recycle=_read_int_env("DB_POOL_RECYCLE", 1800, minimum=30),
    )


def get_auth_settings() -> AuthSettings:
    """Return Supabase JWT verification settings without exposing secrets."""
    load_backend_env()
    supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/") or None
    jwks_url = os.getenv("SUPABASE_JWKS_URL", "").strip() or (
        f"{supabase_url}/auth/v1/.well-known/jwks.json" if supabase_url else None
    )
    jwt_issuer = os.getenv("SUPABASE_JWT_ISSUER", "").strip() or (
        f"{supabase_url}/auth/v1" if supabase_url else None
    )
    jwt_audience = os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated").strip() or "authenticated"
    jwt_secret = os.getenv("SUPABASE_JWT_SECRET", "").strip() or None
    leeway = _read_int_env("SUPABASE_JWT_LEEWAY", 10, minimum=0)
    return AuthSettings(
        supabase_url=supabase_url,
        jwks_url=jwks_url,
        jwt_issuer=jwt_issuer,
        jwt_audience=jwt_audience,
        jwt_secret=jwt_secret,
        jwt_leeway_seconds=leeway,
    )


def get_cors_origins() -> list[str]:
    """Return allowed CORS origins from CORS_ORIGINS env or safe local dev defaults."""
    load_backend_env()
    raw = os.getenv("CORS_ORIGINS", "").strip()
    if not raw:
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]
