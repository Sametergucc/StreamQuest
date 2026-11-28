from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import Settings


def engine_for(settings: Settings):
    if not settings.database_url.startswith("postgresql+psycopg://"):
        raise ValueError("Phase 2 requires PostgreSQL via psycopg")
    return create_engine(settings.database_url, pool_pre_ping=True)


def session_for(engine):
    with Session(engine) as session:
        yield session
