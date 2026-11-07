"""Test harness. Runs against a REAL PostgreSQL database named by TEST_DATABASE_URL.

The schema is built from scratch with Alembic (so migrations are exercised) and reference data is seeded once
per session. Business tables are emptied after every test. All data is synthetic.
"""
import os
import uuid
from secrets import token_urlsafe
from datetime import date
from decimal import Decimal

import pytest

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://postgres@localhost:54329/efm_fir_test")
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret-0123456789"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["FIELD_ENCRYPTION_KEY"] = token_urlsafe(48)
os.environ["HMAC_LOOKUP_KEY"] = token_urlsafe(48)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AppUser, FinancialImpact, FraudType, Incident, IncidentSource, IncidentStatus, Role, UserRole,
)

PASSWORD = "Synthetic-Pass-123"


@pytest.fixture(scope="session", autouse=True)
def _database():
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    from scripts.seed_reference_data import seed

    seed()
    yield


@pytest.fixture(autouse=True)
def _clean():
    yield
    with engine.begin() as conn:
        conn.execute(text(
            "TRUNCATE audit_logs, revoked_tokens, entity_association_history, incident_indicators, entity_indicators, victim_indicators, historical_indicators, related_incidents, incident_status_history, incident_entities, "
            "incident_victims, investigation_notes, evidence_metadata, financial_impacts, incidents, entities, victims, "
            "user_roles, app_users CASCADE"
        ))


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


def make_user(db, *, username="user1", role="EFM Officer", active=True, password=PASSWORD, full_name=None) -> AppUser:
    user = AppUser(
        username=username, full_name=full_name or username.title(), email=f"{username}@example.test",
        password_hash=hash_password(password), is_active=active,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=db.scalar(select(Role.id).where(Role.name == role))))
    db.commit()
    return user


def login(client, username, password=PASSWORD):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def auth_headers(client, username, password=PASSWORD) -> dict:
    res = login(client, username, password)
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def actors(db, client):
    """One synthetic user per role, plus ready-made auth headers."""
    roles = {
        "admin": "System Administrator", "manager": "EFM Manager", "supervisor": "EFM Supervisor",
        "officer": "EFM Officer", "readonly": "Read-Only EFM User",
    }
    users = {key: make_user(db, username=key, role=role) for key, role in roles.items()}
    return {"users": users, "headers": {k: auth_headers(client, k) for k in roles}}


def add_incident(db, user, *, ref, when, fraud_type, status, source=None, exposure="0", loss="0", recovered="0",
                 confirmed=False, desc="Synthetic incident", severity=None, subtype=None):
    ft = db.scalar(select(FraudType).where(FraudType.name == fraud_type))
    sub = None
    if subtype:
        from app.models import FraudSubtype

        sub = db.scalar(select(FraudSubtype).where(FraudSubtype.name == subtype, FraudSubtype.fraud_type_id == ft.id))
    st = db.scalar(select(IncidentStatus).where(IncidentStatus.name == status))
    src = db.scalar(select(IncidentSource).where(IncidentSource.name == source)) if source else None
    inc = Incident(
        incident_ref=ref, incident_date=when, date_detected=when, fraud_type_id=ft.id,
        fraud_subtype_id=sub.id if sub else None, status_id=st.id, source_id=src.id if src else None,
        brief_description=desc, severity=severity, registered_by_id=user.id, is_confirmed_fraud=confirmed,
    )
    db.add(inc)
    db.flush()
    db.add(FinancialImpact(
        incident_id=inc.id, currency="ETB", total_exposure=Decimal(exposure), actual_loss=Decimal(loss),
        recovered_amount=Decimal(recovered),
    ))
    db.commit()
    return inc
