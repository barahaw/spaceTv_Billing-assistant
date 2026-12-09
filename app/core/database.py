"""SQLite database engine, session management and initialization."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import PATHS


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker] = None


def _enable_sqlite_fk(dbapi_conn, _record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def build_engine(db_url: Optional[str] = None) -> Engine:
    if db_url is None:
        db_url = f"sqlite:///{PATHS.database_file.as_posix()}"
    engine = create_engine(
        db_url,
        future=True,
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", _enable_sqlite_fk)
    return engine


def configure_database(db_url: Optional[str] = None) -> Engine:
    """(Re)configure the global engine/session factory (used by tests)."""
    global _engine, _SessionFactory
    _engine = build_engine(db_url)
    _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        configure_database()
    assert _engine is not None
    return _engine


def get_session_factory() -> sessionmaker:
    global _SessionFactory
    if _SessionFactory is None:
        configure_database()
    assert _SessionFactory is not None
    return _SessionFactory


def init_db() -> None:
    """Create all tables if they do not exist and apply light migrations."""
    # Import models so they register with Base.metadata.
    from app.models import distributor, document, settings, subscription  # noqa: F401

    engine = get_engine()
    Base.metadata.create_all(engine)
    _apply_light_migrations(engine)


def _apply_light_migrations(engine: Engine) -> None:
    """Add newly-introduced columns to existing SQLite databases.

    Uses ADD COLUMN only (safe, non-destructive) so existing data survives
    application upgrades.
    """
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "subscriptions" not in inspector.get_table_names():
        return
    existing = {c["name"] for c in inspector.get_columns("subscriptions")}
    additions = {
        "whatsapp_message": "TEXT",
    }
    with engine.begin() as conn:
        for column, sql_type in additions.items():
            if column not in existing:
                conn.execute(
                    text(f"ALTER TABLE subscriptions ADD COLUMN {column} {sql_type}")
                )


@contextmanager
def get_session() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
