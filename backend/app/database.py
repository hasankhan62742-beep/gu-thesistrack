"""Database session / engine.

Default is a local SQLite file so the app boots without Postgres.
Set DATABASE_URL to a PostgreSQL DSN in production (see .env.example).
"""
from __future__ import annotations

import os

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "sqlite:///./thesistrack.db"
)
# Supabase (and most managed Postgres) hands out a bare postgresql:// DSN.
# SQLAlchemy needs an explicit driver; normalize to psycopg (the driver in
# requirements.txt) so a pasted Supabase DSN works verbatim.
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgresql://"):]
if os.environ.get("ENVIRONMENT", "development").lower() == "production" \
        and not DATABASE_URL.startswith("postgres"):
    raise RuntimeError(
        "DATABASE_URL must be a PostgreSQL DSN in production "
        "(refusing to fall back to local SQLite)")
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db(request: Request = None):
    """One session per request. On PostgreSQL, installs the RLS session
    context (app.tenant_id / app.user_id / app.user_role) from the
    request's Bearer token so the policies in db/migrations/0003_rls.sql
    bind; on SQLite this is a no-op. Unauthenticated requests get no
    context and RLS then fails closed for tenant tables (the login
    endpoint's users SELECT is the single documented exception)."""
    db = SessionLocal()
    try:
        from .rls import install_rls_context, user_from_bearer
        install_rls_context(db, user_from_bearer(request))
        yield db
    finally:
        db.close()
