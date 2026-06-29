"""Shared SQLAlchemy engine, declarative base, and session dependency.

All Postgres-backed models (auth users + the pgvector concept index) register on
this single `Base` so one `init_db()` provisions the schema.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy import text as sa_text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create the pgvector extension and all tables. Idempotent."""
    # Import models so they register on Base.metadata before create_all.
    import app.auth.models  # noqa: F401
    import app.retrieval.vector_store  # noqa: F401

    with engine.begin() as conn:
        conn.execute(sa_text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
