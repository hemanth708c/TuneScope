"""Database runtime setup; connections are established only when requested."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import get_database_url


@dataclass(frozen=True)
class DatabaseRuntime:
    engine: Engine
    session_factory: sessionmaker[Session]


def create_database_runtime() -> DatabaseRuntime | None:
    """Create the engine/session factory without opening a connection.

    Returns ``None`` when DATABASE_URL is not configured. This function is
    deliberately not called at module import time.
    """
    url = get_database_url(required=False)
    if url is None:
        return None

    engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
    return DatabaseRuntime(
        engine=engine,
        session_factory=sessionmaker(bind=engine, expire_on_commit=False, class_=Session),
    )


def check_database_readiness(engine: Engine) -> bool:
    """Run the same lightweight readiness query at startup and on demand."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return False
    return True
