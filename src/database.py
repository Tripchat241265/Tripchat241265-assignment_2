# CON-01: fixed stack is Python 3 + FastAPI + SQLAlchemy + SQLite.
# CON-03: single-instance deployment backed by one shared SQLite database;
# uniqueness checks and rate limiting rely on this single connection, not
# distributed coordination. See docs/architecture-plan.md, Task 1.
"""SQLAlchemy engine, session factory, and declarative base."""

from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./url_shortener.db")

_is_sqlite = DATABASE_URL.startswith("sqlite")
# ":memory:" SQLite databases are per-connection: without StaticPool,
# SQLAlchemy's connection pool hands out a *new* connection per request,
# each seeing its own empty, tableless in-memory database (confirmed by
# actually running the app against sqlite:///:memory: -- every request
# after the first failed with "no such table"). File-based SQLite doesn't
# have this problem since every connection points at the same file, but we
# pin to a single connection for any SQLite URL for consistency and to
# make :memory: usable for fast, isolated tests (see tests/conftest.py).
_engine_kwargs: dict = {"connect_args": {"check_same_thread": False}} if _is_sqlite else {}
if _is_sqlite:
    _engine_kwargs["poolclass"] = StaticPool

# check_same_thread=False is required for SQLite under FastAPI's threaded
# request handling; safe here only because of the single-instance
# constraint (CON-03) — this is not a concurrency-safe pattern for a
# multi-process deployment.
engine = create_engine(DATABASE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a request-scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
