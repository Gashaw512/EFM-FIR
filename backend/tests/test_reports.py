from datetime import date

from sqlalchemy import select

from app.models import AuditLog, Incident
from tests.conftest import add_incident


def test_csv_export_is_permission_checked_filtered_safe_and_audited(client, actors, db):
    first = add_incident(db, actors["users"]["officer"], ref="CSV-1", when=date(2026, 6, 1),
                         fraud_type="Card Linkage Change", status="Submitted", severity="High")
    first.brief_description = "=HYPERLINK(\"https://invalid.test\",\"synthetic\")"
    add_incident(db, actors["users"]["officer"], ref="CSV-2", when=date(2026, 7, 1),
                 fraud_type="Card Linkage Change", status="Submitted", severity="Low")
    db.commit()

    denied = client.get("/api/reports/incidents.csv", headers=actors["headers"]["supervisor"])
    assert denied.status_code == 403
    response = client.get("/api/reports/incidents.csv", params={"date_from": "2026-06-01", "date_to": "2026-06-30"},
                          headers=actors["headers"]["manager"])
    assert response.status_code == 200
    assert "CSV-1" in response.text and "CSV-2" not in response.text
    assert "'=HYPERLINK" in response.text
    assert "transaction_reference" not in response.text and "evidence" not in response.text
    assert db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_REGISTER_EXPORTED")) is not None
    assert client.get("/api/audit", headers=actors["headers"]["officer"]).status_code == 403
    audit_page = client.get("/api/audit", params={"search": "INCIDENT_REGISTER_EXPORTED"}, headers=actors["headers"]["admin"])
    assert audit_page.status_code == 200 and audit_page.json()["total"] >= 1
    assert "previous_value" not in audit_page.text and "new_value" not in audit_page.text
    financial_report = client.get("/api/reports/summary.csv", params={"group_by": "financial", "start_date": "2026-06-01", "end_date": "2026-06-30"}, headers=actors["headers"]["manager"])
    assert financial_report.status_code == 200 and "Currency,Financial Loss" in financial_report.text and "ETB" in financial_report.text
    monthly_report = client.get("/api/reports/summary.csv", params={"group_by": "monthly_financial", "start_date": "2026-06-01", "end_date": "2026-06-30"}, headers=actors["headers"]["manager"])
    assert monthly_report.status_code == 200 and "2026-06,ETB" in monthly_report.text

