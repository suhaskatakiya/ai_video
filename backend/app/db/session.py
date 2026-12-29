"""PostgreSQL SQLAlchemy 2.0 engine, connection pooling, and session management."""

import logging
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_engine() -> Engine:
    """Create and cache a pooled PostgreSQL SQLAlchemy 2.0 Engine."""
    settings = get_settings()
    if not settings.database_url.startswith("postgresql"):
        raise RuntimeError(
            "FrameTest AI requires a PostgreSQL DATABASE_URL (postgresql+psycopg://...). "
            "SQLite substitution is intentionally disallowed."
        )

    return create_engine(
        settings.database_url,
        echo=settings.db_echo,
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Return cached SQLAlchemy sessionmaker bound to the pooled engine."""
    return sessionmaker(
        bind=get_engine(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )


def reset_db_caches() -> None:
    """Dispose existing pooled connections and clear caches (used by tests)."""
    if get_engine.cache_info().currsize > 0:
        try:
            get_engine().dispose()
        except Exception:  # pragma: no cover - defensive cleanup
            pass
    get_session_factory.cache_clear()
    get_engine.cache_clear()


def check_database_health() -> tuple[str, str | None]:
    """Execute a lightweight `SELECT 1` probe against PostgreSQL.

    Returns `(status, detail)` without raising so health endpoints can report
    degraded readiness honestly.
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return "connected", None
    except SQLAlchemyError as exc:
        logger.warning("Database health check failed: %s", exc.__class__.__name__)
        return "unreachable", exc.__class__.__name__
    except RuntimeError as exc:
        logger.warning("Database configuration invalid: %s", exc)
        return "misconfigured", str(exc)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional SQLAlchemy session."""
    session_local = get_session_factory()
    db = session_local()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
