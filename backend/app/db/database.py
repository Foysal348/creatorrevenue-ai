"""SQLAlchemy 2.0 database setup supporting Neon PostgreSQL and local SQLite."""

import logging
import time
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def normalize_database_url(raw_url: str) -> str:
    """Ensure PostgreSQL URLs use the psycopg v3 SQLAlchemy driver."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url.split("://", 1)[0]:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def build_engine(database_url: str | None = None):
    """Build SQLAlchemy engine configured for Neon PostgreSQL or SQLite."""
    settings = get_settings()
    resolved_url = normalize_database_url(database_url or settings.database_url)
    is_sqlite = resolved_url.startswith("sqlite")

    if is_sqlite:
        engine = create_engine(
            resolved_url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(
        resolved_url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
        connect_args={"connect_timeout": 10},
    )


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def init_db(target_engine=None, max_retries: int = 3) -> None:
    """Initialize database tables with Neon cold wake-up retry + optional pgvector."""
    active_engine = target_engine or engine
    settings = get_settings()

    # Ensure models are imported before metadata.create_all
    from app.db import models  # noqa: F401

    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            with active_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                if (
                    settings.pgvector_enabled
                    and active_engine.dialect.name == "postgresql"
                ):
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                conn.commit()

            Base.metadata.create_all(bind=active_engine)
            return
        except Exception as exc:  # pragma: no cover - exercised under transient DB wake-up
            last_exc = exc
            wait_seconds = 0.75 * (2 ** (attempt - 1))
            logger.warning(
                "Database initialization attempt %d/%d failed (%s); retrying in %.2fs",
                attempt,
                max_retries,
                exc,
                wait_seconds,
            )
            time.sleep(wait_seconds)

    if last_exc is not None:
        raise last_exc


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_health() -> tuple[str, float, bool]:
    """Return (dialect_name, latency_ms, ok)."""
    start = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return engine.dialect.name, latency_ms, True
    except Exception:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return engine.dialect.name, latency_ms, False
