"""SQLAlchemy engine and session management with Neon/PostgreSQL pooling support."""

import os
from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

database_url = settings.normalized_database_url
is_sqlite = database_url.startswith("sqlite")
is_pooled_neon = (not is_sqlite) and ("-pooler." in database_url or "pooler" in database_url)
is_serverless = os.environ.get("VERCEL") == "1"

connect_args: dict[str, Any] = {}
if is_sqlite:
    connect_args["check_same_thread"] = False
elif is_pooled_neon:
    # Disable server-side prepared statements when connecting via Neon PgBouncer pooler
    connect_args["prepare_threshold"] = None

pool_kwargs = (
    {}
    if is_sqlite
    else {
        "pool_size": min(settings.db_pool_size, 2) if is_serverless else settings.db_pool_size,
        "max_overflow": (
            min(settings.db_max_overflow, 3) if is_serverless else settings.db_max_overflow
        ),
        "pool_timeout": settings.db_pool_timeout_seconds,
        "pool_recycle": settings.db_pool_recycle_seconds,
    }
)

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    future=True,
    connect_args=connect_args,
    **pool_kwargs,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
