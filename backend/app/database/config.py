"""Environment-backed database settings; parsing does not open a connection."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL, make_url


class DatabaseConfigurationError(ValueError):
    """Raised when DATABASE_URL is absent or is not a PostgreSQL/Psycopg URL."""


def get_database_url(*, required: bool = True) -> URL | None:
    """Read and validate DATABASE_URL without connecting to the database."""
    env_file = Path(__file__).resolve().parents[3] / "backend" / ".env"
    load_dotenv(env_file, override=False)
    configured = os.getenv("DATABASE_URL", "").strip()
    if not configured:
        if required:
            raise DatabaseConfigurationError(
                "DATABASE_URL is not configured. Copy backend/.env.example to backend/.env and set a local PostgreSQL URL."
            )
        return None

    try:
        url = make_url(configured)
    except Exception as exc:
        raise DatabaseConfigurationError("DATABASE_URL is not a valid SQLAlchemy URL.") from exc

    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    elif url.drivername != "postgresql+psycopg":
        raise DatabaseConfigurationError(
            "DATABASE_URL must use PostgreSQL with the Psycopg 3 driver."
        )
    return url
