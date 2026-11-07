"""Load a clearly synthetic, repeatable demonstration dataset into isolated PostgreSQL only.

Run from backend/ with UAT_DATABASE_URL set to an existing local database whose name includes
"test" or "uat". Never point this script at the configured application database.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings


def _target_url():
    raw = os.environ.get("UAT_DATABASE_URL")
    if not raw:
        raise SystemExit("Set UAT_DATABASE_URL to an isolated local PostgreSQL test/UAT database.")
    target = make_url(raw)
    configured = make_url(get_settings().database_url)
    if target.host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Refusing to seed a non-local database.")
    if not target.database or not any(x in target.database.casefold() for x in ("test", "uat")):
        raise SystemExit("Refusing a database without 'test' or 'uat' in its name.")
    if (target.host, target.port, target.database) == (configured.host, configured.port, configured.database):
        raise SystemExit("Refusing to seed the configured application database.")
    return target


def main() -> None:
    target = _target_url()
    os.environ["DATABASE_URL"] = target.render_as_string(hide_password=False)
    get_settings.cache_clear()

    from app.db.session import engine
    from app.models import (
        AppUser, Branch, Entity, EntityAssociationHistory, EntityIdentifier, EntityIndicator,
        FinancialImpact, FraudType, HistoricalIndicator, Incident, IncidentEntity,
        IncidentIndicator, IncidentSource, IncidentStatus, IncidentVictim, Victim, VictimIndicator,
    )
    from app.services.audit import record_audit
    from app.services.field_crypto import encrypt_field, lookup_hmac
    from app.services.rbac import sync_rbac
    from scripts.seed_reference_data import seed as seed_reference_data

    settings = get_settings()
    if len(settings.field_encryption_key.encode()) < 32 or len(settings.hmac_lookup_key.encode()) < 32:
        raise SystemExit("Configure valid UAT-only field encryption and HMAC keys before seeding.")
    with engine.connect() as conn:
        tables = set(inspect(conn).get_table_names(schema="public"))
        if "alembic_version" not in tables or conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() != "0005":
            raise SystemExit("The UAT database must already be migrated to revision 0005.")

    seed_reference_data()
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with SessionLocal() as db:
        prefix = "EFM-UAT-DEMO-"
        existing = list(db.scalars(select(Incident.incident_ref).where(Incident.incident_ref.like(f"{prefix}%"))))
        if existing:
            if len(existing) == 8:
                print("Synthetic UAT dataset already present (8 incidents); no records changed.")
                return
            raise SystemExit("Partial UAT dataset detected. Do not append; use a fresh isolated UAT database.")

        sync_rbac(db)
        # Extra exact-name types are added only to this clearly identified UAT database.
        names = ["Social Engineering Fraud", "Guarantee Commission", "Over Withdrawal", "DR from No DR",
                 "Card Linkage Change", "Unauthorized Cross Currency", "Unauthorized Digital Transaction",
                 "Suspicious CHD Reversal"]
        type_map = {t.name: t for t in db.scalars(select(FraudType))}
        for order, name in enumerate(names):
            if name not in type_map:
                item = FraudType(name=name, is_active=True, sort_order=order)
                db.add(item)
                db.flush()
                type_map[name] = item
        source_names = ["Customer Reported", "Branch Reported", "EFM Manual Identification"]
        sources = {s.name: s for s in db.scalars(select(IncidentSource).where(IncidentSource.name.in_(source_names)))}
        statuses = {s.name: s for s in db.scalars(select(IncidentStatus))}
        required_statuses = ["Submitted", "Under Review", "Under Investigation", "Pending Approval", "Closed", "Rejected"]
        if any(name not in statuses for name in required_statuses) or any(name not in sources for name in source_names):
            raise SystemExit("Existing approved sources/statuses are missing. Seed approved reference data first.")

        branches = []
        for index, name in enumerate(("UAT Synthetic Branch Alpha", "UAT Synthetic Branch Beta", "UAT Synthetic Branch Gamma"), 1):
            branch = Branch(code=f"UAT-BR-{index:02d}", name=name, is_active=True)
            db.add(branch)
            branches.append(branch)

        def actor(username: str, full_name: str) -> AppUser:
            user = AppUser(username=username, full_name=full_name, email=f"{username}@uat.invalid",
                           password_hash=None, is_active=False)
            db.add(user)
            return user

        registrar = actor("uat.synthetic.registrar", "UAT Synthetic Registrar")
        reviewer = actor("uat.synthetic.reviewer", "UAT Synthetic Reviewer")
        db.flush()

        dates = [date(2026, 1, 12), date(2026, 2, 8), date(2026, 3, 17), date(2026, 4, 4),
                 date(2026, 5, 23), date(2026, 6, 16), date(2026, 7, 9), date(2026, 8, 28)]
        amounts = [
            ("ETB", "125000.00", "25000.00"), ("ETB", "58000.00", "0.00"),
            ("USD", "420.00", "120.00"), ("ETB", "91000.00", "91000.00"),
            ("EUR", "750.00", "200.00"), ("ETB", "30000.00", "0.00"),
            ("USD", "1850.00", "500.00"), ("ETB", "67000.00", "15000.00"),
        ]
        status_names = ["Submitted", "Under Review", "Under Investigation", "Pending Approval",
                        "Under Investigation", "Closed", "Rejected", "Submitted"]
        severities = ["High", "Critical", "Medium", "High", "Critical", "Low", "High", "Medium"]
        incidents = []
        for index, (name, when, financial, status_name, severity) in enumerate(zip(names, dates, amounts, status_names, severities), 1):
            currency, loss, recovered = financial
            incident = Incident(
                incident_ref=f"{prefix}{index:03d}", incident_date=when, date_detected=when,
                fraud_type_id=type_map[name].id, source_id=sources[source_names[(index - 1) % len(source_names)]].id,
                status_id=statuses[status_name].id, branch_id=branches[(index - 1) % len(branches)].id,
                severity=severity, brief_description=f"SYNTHETIC UAT ONLY: {name} example {index:02d}",
                registered_by_id=registrar.id, last_updated_by_id=reviewer.id,
                is_confirmed_fraud=index in {4, 6},
            )
            db.add(incident)
            db.flush()
            loss_value, recovered_value = Decimal(loss), Decimal(recovered)
            db.add(FinancialImpact(incident_id=incident.id, currency=currency, attempted_amount=loss_value,
                successful_amount=loss_value, total_exposure=loss_value, actual_loss=loss_value,
                recovered_amount=recovered_value))
            incidents.append(incident)
            record_audit(db, user_id=registrar.id, action="INCIDENT_REGISTERED", record_type="incident",
                         record_ref=incident.incident_ref, new_value={"synthetic_uat": True})

        entity_specs = [
            ("EFM-ENT-UAT-001", "Individual", "UAT Synthetic Person 001", "Suspected", [(0, "Suspected"), (1, "Suspected")]),
            ("EFM-ENT-UAT-002", "Individual", "UAT Synthetic Person 002", "Confirmed", [(3, "Confirmed"), (4, "Confirmed")]),
            ("EFM-ENT-UAT-003", "Organization", "UAT Synthetic Organization 003", "Reported", [(6, "Reported")]),
        ]
        entities = []
        for entity_ref, entity_type, full_name, _status, links in entity_specs:
            entity = Entity(entity_ref=entity_ref, entity_type=entity_type, created_by_id=registrar.id,
                            first_observed_date=min(dates[i] for i, _ in links),
                            last_observed_date=max(dates[i] for i, _ in links))
            db.add(entity)
            db.flush()
            entity_ident = EntityIdentifier(entity_id=entity.id, identifier_type="Full Name",
                value_encrypted=encrypt_field(full_name), lookup_hmac=lookup_hmac("Full Name", full_name))
            db.add(entity_ident)
            entities.append(entity)
            for i, association_status in links:
                evidence = f"UAT-EVIDENCE-{incidents[i].incident_ref}"
                reason = "Synthetic UAT reviewer approval with test-only evidence reference" if association_status == "Confirmed" else "Synthetic UAT reported association"
                link = IncidentEntity(incident_id=incidents[i].id, entity_id=entity.id, role="Associated party",
                    association_status=association_status, source="Synthetic UAT dataset", evidence_reference=evidence,
                    confidence=Decimal("92.00") if association_status == "Confirmed" else Decimal("65.00"),
                    reviewed_by_id=reviewer.id if association_status == "Confirmed" else None,
                    reviewed_at=datetime.now(timezone.utc) if association_status == "Confirmed" else None,
                    review_reason=reason if association_status == "Confirmed" else None)
                db.add(link)
                db.add(EntityAssociationHistory(incident_id=incidents[i].id, entity_id=entity.id,
                    previous_status="Reported" if association_status == "Confirmed" else None,
                    new_status=association_status, reason=reason, evidence_reference=evidence,
                    changed_by_id=reviewer.id if association_status == "Confirmed" else registrar.id))
            record_audit(db, user_id=registrar.id, action="ENTITY_CREATED", record_type="entity",
                         record_ref=entity.entity_ref, new_value={"synthetic_uat": True})

        victim_specs = [
            ("EFM-VIC-UAT-001", "UAT Synthetic Victim 001", "SYN-UAT-CUSTOMER-001", "SYN-UAT-BENEFICIARY-001", "+999000000101", [0, 1]),
            ("EFM-VIC-UAT-002", "UAT Synthetic Victim 002", "SYN-UAT-CUSTOMER-002", "SYN-UAT-BENEFICIARY-002", "+999000000102", [2, 3]),
            ("EFM-VIC-UAT-003", "UAT Synthetic Victim 003", "SYN-UAT-CUSTOMER-003", "SYN-UAT-BENEFICIARY-003", "+999000000103", [4, 7]),
        ]
        victims = []
        for victim_ref, full_name, customer_ref, account, phone, incident_indexes in victim_specs:
            victim = Victim(victim_ref=victim_ref, full_name_encrypted=encrypt_field(full_name),
                customer_reference=None, customer_reference_encrypted=encrypt_field(customer_ref),
                customer_reference_hmac=lookup_hmac("Customer Reference", customer_ref),
                account_reference_encrypted=encrypt_field(account), account_reference_hmac=lookup_hmac("Bank Account", account),
                phone_encrypted=encrypt_field(phone), phone_hmac=lookup_hmac("Telephone Number", phone),
                branch_id=branches[len(victims) % len(branches)].id, customer_segment="Synthetic UAT",
                claim_status="Under Review", notification_status="Notified", created_by_id=registrar.id)
            db.add(victim)
            db.flush()
            victims.append(victim)
            for i in incident_indexes:
                db.add(IncidentVictim(incident_id=incidents[i].id, victim_id=victim.id,
                                      currency=amounts[i][0]))
            record_audit(db, user_id=registrar.id, action="VICTIM_CREATED", record_type="victim",
                         record_ref=victim.victim_ref, new_value={"synthetic_uat": True})

        indicator_specs = [
            ("Beneficiary Account", "SYN-UAT-BENEFICIARY-001", [0, 1, 4], entities[0], victims[0]),
            ("Telephone Number", "+999000000101", [1, 3, 6], entities[1], victims[0]),
            ("Transaction Reference", "SYN-UAT-TXN-REF-0099", [2, 7], entities[2], victims[2]),
        ]
        for kind, value, incident_indexes, entity, victim in indicator_specs:
            indicator = HistoricalIndicator(indicator_type=kind, value_encrypted=encrypt_field(value),
                lookup_hmac=lookup_hmac(kind, value), first_observed_date=min(dates[i] for i in incident_indexes),
                last_observed_date=max(dates[i] for i in incident_indexes), created_by_id=registrar.id)
            db.add(indicator)
            db.flush()
            db.add(EntityIndicator(entity_id=entity.id, indicator_id=indicator.id))
            db.add(VictimIndicator(victim_id=victim.id, indicator_id=indicator.id))
            for i in incident_indexes:
                db.add(IncidentIndicator(incident_id=incidents[i].id, indicator_id=indicator.id,
                                         role="Synthetic historical indicator", created_by_id=registrar.id))
            record_audit(db, user_id=registrar.id, action="INDICATOR_CREATED", record_type="historical_indicator",
                         record_ref=str(indicator.id), new_value={"indicator_type": kind, "synthetic_uat": True})

        db.commit()
        print("Loaded synthetic UAT dataset: 8 incidents, 3 entities, 3 victims, 3 indicators; all records use UAT markers.")


if __name__ == "__main__":
    main()
