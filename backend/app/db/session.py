from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings, validate_demo_database_scope

_settings = get_settings()
validate_demo_database_scope(_settings)

engine = create_engine(_settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one transaction-scoped session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
