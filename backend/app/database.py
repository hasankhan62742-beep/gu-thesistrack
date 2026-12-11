"""Database session / engine.

Default is a local SQLite file so the app boots without Postgres.
Set DATABASE_URL to a PostgreSQL DSN in production (see .env.example).
"""
from __future__ import annotations

import os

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
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
