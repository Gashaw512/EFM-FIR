"""Exercise fresh migration 0001 -> 0007 and preservation from revision 0004.

Run from backend/ with TEST_DATABASE_URL naming an empty, isolated *_test or *_uat database.
The script refuses the configured application database and non-loopback PostgreSQL hosts.
"""
from __future__ import annotations

import os
import uuid
from datetime import date

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.core.config import get_settings


def _test_url():
    test_url_raw = os.environ.get("TEST_DATABASE_URL")
    if not test_url_raw:
        raise SystemExit("Set TEST_DATABASE_URL to a disposable local *_test or *_uat database.")
    test_url = make_url(test_url_raw)
    app_url = make_url(get_settings().database_url)
    if test_url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Refusing a non-local test database host.")
    if not test_url.database or not ("test" in test_url.database.casefold() or "uat" in test_url.database.casefold()):
        raise SystemExit("Refusing a database without 'test' or 'uat' in its name.")
    if test_url.database == app_url.database and test_url.host == app_url.host and test_url.port == app_url.port:
        raise SystemExit("Refusing to use the configured application database for migration verification.")
    return test_url


def _create_mid_chain_fixture(test_url) -> tuple[set[str], str]:
    os.environ["DATABASE_URL"] = test_url.render_as_string(hide_password=False)
    get_settings.cache_clear()
    cfg = Config("alembic.ini")
    engine = create_engine(test_url)
    with engine.connect() as conn:
        existing = inspect(conn).get_table_names(schema="public")
        if existing:
            raise SystemExit("The isolated migration-test database must be empty; refusing to alter existing tables.")
    command.upgrade(cfg, "0004")

    user_id, fraud_type_id, status_id, incident_id = [uuid.uuid4() for _ in range(4)]
    incident_ref = "EFM-UAT-MIGRATION-PRESERVE-0001"
    with engine.begin() as conn:
        for role_name in ("System Administrator", "EFM Manager", "EFM Supervisor", "EFM Officer", "Read-Only EFM User"):
            conn.execute(text("INSERT INTO roles (id, name) VALUES (:id, :name)"), {"id": uuid.uuid4(), "name": role_name})
        conn.execute(text("""INSERT INTO app_users (id, username, full_name, email, is_active)
            VALUES (:id, 'uat.migration.synthetic', 'UAT Synthetic Registrar', 'registrar@uat.invalid', true)"""), {"id": user_id})
        conn.execute(text("""INSERT INTO fraud_types (id, name, is_active, sort_order)
            VALUES (:id, 'UAT Synthetic Type', true, 0)"""), {"id": fraud_type_id})
        conn.execute(text("""INSERT INTO incident_statuses (id, name, is_terminal, is_active, sort_order)
            VALUES (:id, 'UAT Synthetic Status', false, true, 0)"""), {"id": status_id})
        conn.execute(text("""INSERT INTO incidents
            (id, incident_ref, incident_date, date_detected, fraud_type_id, status_id,
             brief_description, registered_by_id)
            VALUES (:id, :ref, :date, :date, :type_id, :status_id, 'SYNTHETIC MIGRATION PRESERVATION CHECK', :user_id)"""),
            {"id": incident_id, "ref": incident_ref, "date": date(2026, 1, 15),
             "type_id": fraud_type_id, "status_id": status_id, "user_id": user_id})
        conn.execute(text("""INSERT INTO financial_impacts
            (id, incident_id, currency, attempted_amount, successful_amount, total_exposure, actual_loss, recovered_amount)
            VALUES (:id, :incident_id, 'ETB', 1000, 1000, 1000, 900, 100)"""),
            {"id": uuid.uuid4(), "incident_id": incident_id})

        table_names = set(inspect(conn).get_table_names(schema="public"))
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0004"
        assert conn.execute(text("SELECT count(*) FROM incidents WHERE incident_ref=:ref"), {"ref": incident_ref}).scalar_one() == 1
    return table_names, incident_ref


def main() -> None:
    test_url = _test_url()
    before_tables, incident_ref = _create_mid_chain_fixture(test_url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(test_url)
    inspector = inspect(engine)
    after_tables = set(inspector.get_table_names(schema="public"))
    assert before_tables <= after_tables, f"Existing tables disappeared: {sorted(before_tables - after_tables)}"
    expected_tables = {"historical_indicators", "incident_indicators", "entity_indicators",
                       "victim_indicators", "entity_association_history"}
    assert expected_tables <= after_tables, f"Missing new tables: {sorted(expected_tables - after_tables)}"
    assert "currency" in {column["name"] for column in inspector.get_columns("incident_victims")}
    assert "reviewed_by_id" in {column["name"] for column in inspector.get_columns("incident_entities")}
    assert inspector.get_foreign_keys("incident_indicators")
    assert inspector.get_indexes("incident_indicators")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0007"
        assert conn.execute(text("SELECT count(*) FROM incidents WHERE incident_ref=:ref"), {"ref": incident_ref}).scalar_one() == 1
        assert conn.execute(text("SELECT actual_loss, recovered_amount FROM financial_impacts f JOIN incidents i ON i.id=f.incident_id WHERE i.incident_ref=:ref"),
                            {"ref": incident_ref}).one() == (900, 100)
    print("Migration 0001 -> 0007 passed on isolated PostgreSQL: schema, revision head, and synthetic incident preservation verified.")
    print("Revisions 0005-0007 are forward-only; use backup restore or a corrective forward migration, not downgrade.")


if __name__ == "__main__":
    main()
