import csv
import io
from datetime import date, datetime

from sqlalchemy import select

from app.models import (
    AuditLog, Branch, Entity, EntityIndicator, FinancialImpact, HistoricalIndicator, Incident, IncidentEntity,
    IncidentIndicator, IncidentVictim, Victim,
)
from app.services.field_crypto import encrypt_field, lookup_hmac
from tests.conftest import add_incident


def test_csv_export_is_permission_checked_filtered_safe_and_audited(client, actors, db):
    first = add_incident(db, actors["users"]["officer"], ref="CSV-1", when=date(2026, 6, 1),
                         fraud_type="Card Linkage Change", status="Submitted", severity="High")
    first.brief_description = "=HYPERLINK(\"https://invalid.test\",\"synthetic\")"
    db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == first.id)).total_exposure = 1250
    first.control_gap_identified = 'Synthetic gap, "dual control"'
    first.external_reference = 'CLARI5,"SYNTHETIC-ALERT-01"'
    assigned_branch = Branch(name="Synthetic Export Branch", code="SYN-EXPORT")
    db.add(assigned_branch)
    db.flush()
    first.branch_id = assigned_branch.id
    second = add_incident(db, actors["users"]["officer"], ref="CSV-2", when=date(2026, 7, 1),
                          fraud_type="Card Linkage Change", status="Submitted", severity="Low")
    db.commit()

    denied = client.get("/api/reports/incidents.csv", headers=actors["headers"]["supervisor"])
    assert denied.status_code == 403
    response = client.get("/api/reports/incidents.csv", params={"date_from": "2026-06-01", "date_to": "2026-06-30"},
                          headers=actors["headers"]["manager"])
    assert response.status_code == 200
    assert datetime.fromisoformat(response.headers["x-report-generated-at"].replace("Z", "+00:00")).tzinfo is not None
    assert "CSV-1" in response.text and "CSV-2" not in response.text
    assert "'=HYPERLINK" in response.text
    assert "transaction_reference" not in response.text and "evidence" not in response.text
    exported_rows = list(csv.reader(io.StringIO(response.text.lstrip("\ufeff"))))
    assert exported_rows[0] == [
        "Incident ID", "Detection Date", "Channel", "Fraud Category", "Fraud Type", "Severity",
        "Brief Description", "Amount Involved", "Financial Loss", "Amount Recovered", "Net Loss", "Control Gap Identified",
        "Currency", "Incident Status", "Incident Registered By", "Responsible Branch", "EFM Alert ID (Clari5)",
    ]
    assert exported_rows[1][0] == "CSV-1"
    assert exported_rows[1][6] == "'=HYPERLINK(\"https://invalid.test\",\"synthetic\")"
    assert exported_rows[1][7] == "1250.00"
    assert exported_rows[1][11] == 'Synthetic gap, "dual control"'
    assert exported_rows[1][15] == assigned_branch.name
    assert exported_rows[1][16] == 'CLARI5,"SYNTHETIC-ALERT-01"'

    all_rows_response = client.get("/api/reports/incidents.csv", headers=actors["headers"]["manager"])
    all_rows = list(csv.reader(io.StringIO(all_rows_response.text.lstrip("\ufeff"))))
    assert [row[0] for row in all_rows[1:]] == ["CSV-2", "CSV-1"]
    assert all_rows[1][15:17] == ["", ""]
    assert db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_REGISTER_EXPORTED")) is not None
    assert client.get("/api/audit", headers=actors["headers"]["officer"]).status_code == 403
    audit_page = client.get("/api/audit", params={"search": "INCIDENT_REGISTER_EXPORTED"}, headers=actors["headers"]["admin"])
    assert audit_page.status_code == 200 and audit_page.json()["total"] >= 1
    exact_incident_audit = client.get("/api/audit", params={"record_ref": "CSV-1"}, headers=actors["headers"]["admin"])
    assert exact_incident_audit.status_code == 200 and exact_incident_audit.json()["items"]
    assert all(item["record_ref"] == "CSV-1" for item in exact_incident_audit.json()["items"])
    assert "previous_value" not in audit_page.text and "new_value" not in audit_page.text
    financial_report = client.get("/api/reports/summary.csv", params={"group_by": "financial", "start_date": "2026-06-01", "end_date": "2026-06-30"}, headers=actors["headers"]["manager"])
    assert financial_report.status_code == 200 and "Currency,Financial Loss" in financial_report.text and "ETB" in financial_report.text
    currency_report = client.get("/api/reports/summary.csv", params={"group_by": "financial", "currency": "USD"}, headers=actors["headers"]["manager"])
    assert currency_report.status_code == 200 and "USD" not in currency_report.text
    currency_register = client.get("/api/reports/incidents.csv", params={"currency": "ETB"}, headers=actors["headers"]["manager"])
    assert currency_register.status_code == 200 and "CSV-1" in currency_register.text
    monthly_report = client.get("/api/reports/summary.csv", params={"group_by": "monthly_financial", "start_date": "2026-06-01", "end_date": "2026-06-30"}, headers=actors["headers"]["manager"])
    assert monthly_report.status_code == 200 and "2026-06,ETB" in monthly_report.text
    recovery_report = client.get("/api/reports/summary.csv", params={"group_by": "monthly_recovery", "start_date": "2026-06-01", "end_date": "2026-06-30"}, headers=actors["headers"]["manager"])
    assert recovery_report.status_code == 200 and "Month,Currency,Amount Recovered" in recovery_report.text
    branch_report = client.get("/api/reports/summary.csv", params={"group_by": "branch", "branch_unassigned": "true"}, headers=actors["headers"]["manager"])
    assert branch_report.status_code == 200 and "Not specified" in branch_report.text


def test_historical_relationship_reports_are_permission_checked_masked_and_linked(client, actors, db):
    actor = actors["users"]["officer"]
    first = add_incident(db, actor, ref="HISTORY-1", when=date(2026, 6, 1),
                         fraud_type="Card Linkage Change", status="Submitted")
    second = add_incident(db, actor, ref="HISTORY-2", when=date(2026, 6, 2),
                          fraud_type="Card Linkage Change", status="Under Review")
    victim = Victim(victim_ref="SYN-VIC-HISTORY", full_name_encrypted=encrypt_field("Synthetic Private Victim"), created_by_id=actor.id)
    entity = Entity(entity_ref="SYN-ENT-HISTORY", entity_type="Organization", association_status="Reported", created_by_id=actor.id)
    indicator_value = "SYNTHETIC-ACCOUNT-4321"
    indicator = HistoricalIndicator(indicator_type="Bank Account", value_encrypted=encrypt_field(indicator_value),
        lookup_hmac=lookup_hmac("Bank Account", indicator_value), created_by_id=actor.id)
    db.add_all([victim, entity, indicator]); db.flush()
    db.add_all([
        IncidentVictim(incident_id=first.id, victim_id=victim.id),
        IncidentVictim(incident_id=second.id, victim_id=victim.id),
        IncidentEntity(incident_id=first.id, entity_id=entity.id, association_status="Reported", role="Reported party"),
        IncidentEntity(incident_id=second.id, entity_id=entity.id, association_status="Suspected", role="Reported party"),
        IncidentIndicator(incident_id=first.id, indicator_id=indicator.id, created_by_id=actor.id),
        IncidentIndicator(incident_id=second.id, indicator_id=indicator.id, created_by_id=actor.id),
    ])
    profile_indicator_value = "SYNTHETIC-PROFILE-INDICATOR-9876"
    profile_indicator = HistoricalIndicator(indicator_type="Beneficiary Account",
        value_encrypted=encrypt_field(profile_indicator_value),
        lookup_hmac=lookup_hmac("Beneficiary Account", profile_indicator_value), created_by_id=actor.id)
    db.add(profile_indicator); db.flush()
    db.add(EntityIndicator(entity_id=entity.id, indicator_id=profile_indicator.id))
    db.commit()

    headers = actors["headers"]["manager"]
    denied = client.get("/api/reports/history.csv", params={"report": "victim"}, headers=actors["headers"]["admin"])
    assert denied.status_code == 403
    victim_csv = client.get("/api/reports/history.csv", params={"report": "victim"}, headers=headers)
    assert victim_csv.status_code == 200 and "SYN-VIC-HISTORY" in victim_csv.text
    assert "x-report-generated-at" in victim_csv.headers
    assert "Synthetic Private Victim" not in victim_csv.text and "HISTORY-1" in victim_csv.text and "HISTORY-2" in victim_csv.text
    entity_csv = client.get("/api/reports/history.csv", params={"report": "entity"}, headers=headers)
    assert entity_csv.status_code == 200 and "SYN-ENT-HISTORY" in entity_csv.text and "Suspected" in entity_csv.text
    indicator_csv = client.get("/api/reports/history.csv", params={"report": "indicator"}, headers=headers)
    assert indicator_csv.status_code == 200 and "****4321" in indicator_csv.text and "****9876" in indicator_csv.text
    assert indicator_value not in indicator_csv.text and profile_indicator_value not in indicator_csv.text
    cross_csv = client.get("/api/reports/history.csv", params={"report": "cross_incident"}, headers=headers)
    assert cross_csv.status_code == 200 and "Shared victim record" in cross_csv.text
    assert "Shared profile association" in cross_csv.text and "Shared indicator association" in cross_csv.text
    filtered = client.get("/api/reports/history.csv", params={"report": "victim", "currency": "USD"}, headers=headers)
    assert filtered.status_code == 200 and "SYN-VIC-HISTORY" not in filtered.text
    assert client.get("/api/reports/history.csv", params={"report": "victim", "date_from": "2026-06-03", "date_to": "2026-06-01"}, headers=headers).status_code == 422
    assert db.scalar(select(AuditLog).where(AuditLog.action == "HISTORICAL_RELATIONSHIP_EXPORTED")) is not None

