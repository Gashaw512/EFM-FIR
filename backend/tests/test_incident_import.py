import csv
import io
from datetime import date

from openpyxl import Workbook
from sqlalchemy import func, select

from app.models import AuditLog, Incident, IncidentStatusHistory


HEADERS = [
    "Incident ID", "Detection Date", "Channel", "Fraud Category", "Fraud Type", "Severity",
    "Incident Brief Description", "Financial Loss", "Amount Recovered", "Net Loss",
    "Control Gap Identified", "Incident Status", "Incident Registered By",
]


def _csv_row(*, incident_id="LEGACY-2020-001", net_loss="75.00", status="Closed"):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(HEADERS)
    writer.writerow([
        incident_id, "2020-04-15", "Branch", "Card Linkage Change", "", "",
        "SYNTHETIC LEGACY RECORD", "100.00", "25.00", net_loss,
        "Legacy control gap", status, "Historical Synthetic Registrar",
    ])
    return output.getvalue().encode("utf-8")


def _upload(client, path, headers, content, *, extra=None):
    return client.post(
        path,
        headers=headers,
        data=extra if extra is not None else {"currency_override": "ETB"},
        files={"file": ("legacy.csv", content, "text/csv")},
    )


def _xlsx_row(*, net_loss="75.00"):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(HEADERS)
    sheet.append([
        "LEGACY-XLSX-001", date(2020, 4, 15), "Branch", "Card Linkage Change", "", "",
        "SYNTHETIC LEGACY XLSX", 100, 25, net_loss, "", "Under Review", "Historical XLSX Registrar",
    ])
    output = io.BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def test_historical_import_preserves_reference_and_registrar_without_confirming_fraud(client, actors, db):
    headers = actors["headers"]["officer"]
    preview = _upload(client, "/api/incidents/import/preview", headers, _csv_row())
    assert preview.status_code == 200, preview.text
    assert preview.json()["valid_rows"] == 1
    assert preview.json()["rows"][0]["incident_id"] == "LEGACY-2020-001"

    response = _upload(client, "/api/incidents/import", headers, _csv_row(), extra={"currency_override": "ETB", "accept_ignored_columns": "false"})
    assert response.status_code == 201, response.text
    assert response.json() == {"imported_count": 1, "incident_ids": ["LEGACY-2020-001"]}

    incident = db.scalar(select(Incident).where(Incident.incident_ref == "LEGACY-2020-001"))
    assert incident is not None
    assert incident.reporting_officer == "Historical Synthetic Registrar"
    assert incident.registered_by_id == actors["users"]["officer"].id
    assert incident.is_confirmed_fraud is False
    assert db.scalar(select(func.count(IncidentStatusHistory.id)).where(IncidentStatusHistory.incident_id == incident.id)) == 1
    assert db.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "INCIDENT_IMPORTED")) == 1

    detail = client.get(f"/api/incidents/{incident.id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["historical_excel_registrar"] == "Historical Synthetic Registrar"
    assert detail.json()["registered_by"] == actors["users"]["officer"].full_name
    assert detail.json()["net_loss"] == "75.00"
    assert detail.json()["status"] == "Closed"


def test_import_rejects_invalid_net_loss_and_existing_incident_id(client, actors, db):
    headers = actors["headers"]["officer"]
    invalid = _upload(client, "/api/incidents/import/preview", headers, _csv_row(net_loss="74.99"))
    assert invalid.status_code == 200
    assert invalid.json()["invalid_rows"] == 1
    assert any("Net Loss does not match" in item["message"] for item in invalid.json()["issues"])
    blocked = _upload(client, "/api/incidents/import", headers, _csv_row(net_loss="74.99"))
    assert blocked.status_code == 422
    assert db.scalar(select(func.count(Incident.id))) == 0

    first = _upload(client, "/api/incidents/import", headers, _csv_row())
    assert first.status_code == 201
    duplicate = _upload(client, "/api/incidents/import/preview", headers, _csv_row())
    assert duplicate.status_code == 200
    assert duplicate.json()["invalid_rows"] == 1
    assert "already exists" in duplicate.json()["issues"][0]["message"]


def test_import_preview_and_commit_are_backend_permission_checked(client, actors):
    manager = actors["headers"]["manager"]
    assert _upload(client, "/api/incidents/import/preview", manager, _csv_row()).status_code == 403
    assert _upload(client, "/api/incidents/import", manager, _csv_row()).status_code == 403


def test_import_requires_explicit_currency_when_source_has_no_currency_column(client, actors):
    headers = actors["headers"]["officer"]
    response = _upload(client, "/api/incidents/import/preview", headers, _csv_row(), extra={})
    assert response.status_code == 200
    assert response.json()["invalid_rows"] == 1
    assert "Currency is missing" in response.json()["issues"][0]["message"]


def test_xlsx_import_accepts_excel_dates_and_validates_saved_net_loss(client, actors):
    headers = actors["headers"]["officer"]
    response = client.post(
        "/api/incidents/import/preview",
        headers=headers,
        data={"currency_override": "ETB"},
        files={"file": ("legacy.xlsx", _xlsx_row(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["valid_rows"] == 1
    assert response.json()["rows"][0]["detection_date"] == "2020-04-15"
