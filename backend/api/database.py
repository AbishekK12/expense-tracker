"""SQLAlchemy PostgreSQL engine, pooling, and transaction-local RLS helpers for PaisaFlow."""

from collections.abc import Iterator
import json
import re

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL, make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, QueuePool

from backend.api.auth import AuthenticatedUser, get_current_user
from backend.api.config import DatabaseSettings, get_database_settings, get_database_url

_CREDENTIAL_PATTERN = re.compile(r"://([^:@/\s]+):([^@/\s]+)@")
_FORBIDDEN_RUNTIME_BASE_ROLES = frozenset({"postgres", "service_role", "supabase_admin"})

_RLS_BIND_SQL = text(
    """
    SELECT
        set_config('role', 'authenticated', true),
        set_config('request.jwt.claim.sub', :sub, true),
        set_config('request.jwt.claim.role', 'authenticated', true),
        set_config('request.jwt.claims', :claims_json, true)
    """
)


def _redact_secrets(message: str) -> str:
    """Mask any userinfo password if present in a driver or engine error string."""
    return _CREDENTIAL_PATTERN.sub(r"://\1:***@", message)


def _normalize_database_url(raw_url: str) -> URL:
    """Parse DATABASE_URL and ensure the SQLAlchemy psycopg v3 driver is selected."""
    try:
        url = make_url(raw_url)
    except ArgumentError as exc:
        raise ValueError("Invalid DATABASE_URL format.") from exc

    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+psycopg")
    elif url.drivername != "postgresql+psycopg":
        raise ValueError(
            f"Unsupported database driver '{url.drivername}'. Expected 'postgresql+psycopg'."
        )
    return url


def _ensure_non_privileged_role(url: URL, *, allow_privileged: bool) -> None:
    """Reject privileged PostgreSQL roles for application runtime connections."""
    if allow_privileged:
        return
    username = (url.username or "").strip()
    if not username:
        raise ValueError("DATABASE_URL must specify the restricted 'app_user' database username.")
    base_role = username.split(".", 1)[0].strip().lower()
    if base_role in _FORBIDDEN_RUNTIME_BASE_ROLES:
        raise ValueError(
            f"Runtime database connections must not use privileged role '{base_role}'. "
            "Use the restricted 'app_user' role."
        )


def _resolve_pool_mode(url: URL, pool_mode: str) -> str:
    """Resolve Supavisor pool mode from explicit configuration or port."""
    normalized = pool_mode.strip().lower()
    if normalized == "auto":
        return "transaction" if url.port == 6543 else "session"
    if normalized in {"session", "transaction"}:
        return normalized
    raise ValueError(f"Unsupported pool_mode '{pool_mode}'. Expected 'auto', 'session', or 'transaction'.")


def create_db_engine(
    database_url: str | None = None,
    *,
    allow_privileged: bool = False,
    settings: DatabaseSettings | None = None,
) -> Engine:
    """Create a SQLAlchemy Engine enforcing sslmode=require and pooler compatibility."""
    cfg = settings or get_database_settings()
    raw_url = database_url if database_url is not None else (cfg.database_url or get_database_url())
    if not raw_url:
        raise RuntimeError("DATABASE_URL is not configured in backend/.env or environment.")

    url = _normalize_database_url(raw_url)
    _ensure_non_privileged_role(url, allow_privileged=allow_privileged)
    pool_mode = _resolve_pool_mode(url, cfg.pool_mode)

    connect_args: dict[str, object] = {"sslmode": "require", "connect_timeout": 10}
    if pool_mode == "transaction":
        # Supavisor transaction pooling multiplexes backend sessions; disable psycopg prepared statements
        # and avoid client-side double-pooling.
        connect_args["prepare_threshold"] = None
        return create_engine(
            url,
            poolclass=NullPool,
            pool_pre_ping=True,
            connect_args=connect_args,
        )

    return create_engine(
        url,
        poolclass=QueuePool,
        pool_size=cfg.pool_size,
        max_overflow=cfg.max_overflow,
        pool_timeout=cfg.pool_timeout,
        pool_recycle=cfg.pool_recycle,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


def create_runtime_db_engine(settings: DatabaseSettings | None = None) -> Engine:
    """Create the FastAPI runtime Engine, strictly forbidding postgres/service_role."""
    cfg = settings or get_database_settings()
    return create_db_engine(cfg.database_url, allow_privileged=False, settings=cfg)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a configured SQLAlchemy Session factory bound to the provided Engine."""
    return sessionmaker(
        bind=engine,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )


def bind_rls_context(session: Session, user: AuthenticatedUser) -> None:
    """Bind transaction-local PostgreSQL role and JWT claims for Supabase RLS."""
    if not session.in_transaction():
        raise RuntimeError("RLS context must be bound inside an active SQLAlchemy transaction.")

    claims_payload = user.claims or {
        "sub": str(user.id),
        "role": "authenticated",
        "aud": "authenticated",
    }
    claims_json = json.dumps(claims_payload, separators=(",", ":"), sort_keys=True)
    session.execute(
        _RLS_BIND_SQL,
        {
            "sub": str(user.id),
            "claims_json": claims_json,
        },
    )


def _get_or_init_session_factory(request: Request) -> sessionmaker[Session]:
    session_factory: sessionmaker[Session] | None = getattr(request.app.state, "session_factory", None)
    if session_factory is not None:
        return session_factory

    settings = get_database_settings()
    if not settings.database_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection is not configured.",
        )

    engine = create_runtime_db_engine(settings)
    session_factory = create_session_factory(engine)
    request.app.state.db_engine = engine
    request.app.state.session_factory = session_factory
    return session_factory


def get_db_session(
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Iterator[Session]:
    """Provide a request-scoped, transaction-bound Session with RLS identity configured."""
    session_factory = _get_or_init_session_factory(request)
    session = session_factory()
    try:
        with session.begin():
            bind_rls_context(session, current_user)
            yield session
    finally:
        session.close()


def verify_database_connection(
    database_url: str | None = None,
    *,
    allow_privileged: bool = True,
) -> int:
    """Execute SELECT 1 against PostgreSQL and dispose the engine safely."""
    engine = create_db_engine(database_url, allow_privileged=allow_privileged)
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()
            return int(result)
    except SQLAlchemyError as exc:
        sanitized = _redact_secrets(str(exc))
        raise RuntimeError(f"Database connection check failed ({type(exc).__name__}): {sanitized}") from None
    finally:
        engine.dispose()
