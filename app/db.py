"""Database engine and session handling. The URL comes from DATABASE_URL and is never logged."""

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models import Base

_DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./loan_simulator.db")
_SQLITE_ARGS = {"check_same_thread": False} if _DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(_DATABASE_URL, connect_args=_SQLITE_ARGS)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Yield a session and close it afterwards (FastAPI dependency and MCP helper)."""
    with SessionLocal() as session:
        yield session


def init_db() -> None:
    """Create all tables if they do not exist (no migrations in this POC)."""
    Base.metadata.create_all(engine)
