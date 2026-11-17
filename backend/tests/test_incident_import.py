import csv
import io
import json
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from sqlalchemy import func, select

from app.models import AuditLog, FinancialImpact, FraudType, Incident, IncidentStatus, IncidentStatusHistory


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
        incident_id, "2020-04-15", "Branch", "Card Linkage Change", "", "High",
        "SYNTHETIC LEGACY RECORD", "100.00", "25.00", net_loss,
        "Legacy control gap", status, "Historical Synthetic Registrar",
    ])
    return output.getvalue().encode("utf-8")


def _upload(client, path, headers, content, *, extra=None):
    payload = dict(extra) if extra is not None else {"currency_override": "ETB"}
    if path == "/api/incidents/import" and "preview_fingerprint" not in payload:
        preview_data = {key: value for key, value in payload.items() if key in {"currency_override", "column_mapping"}}
        preview = client.post(
            "/api/incidents/import/preview", headers=headers, data=preview_data,
            files={"file": ("legacy.csv", content, "text/csv")},
        )
        if preview.status_code == 200:
            payload["preview_fingerprint"] = preview.json()["preview_fingerprint"]
    return client.post(
        path,
        headers=headers,
        data=payload,
        files={"file": ("legacy.csv", content, "text/csv")},
    )


def _xlsx_row(*, net_loss="75.00"):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(HEADERS)
    sheet.append([
        "LEGACY-XLSX-001", date(2020, 4, 15), "Branch", "Card Linkage Change", "", "Medium",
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
    assert response.json()["imported_count"] == 1
    assert response.json()["complete_count"] == 1
    assert response.json()["incomplete_count"] == 0
    assert response.json()["rejected_count"] == 0
    assert response.json()["incident_ids"] == ["LEGACY-2020-001"]

    incident = db.scalar(select(Incident).where(Incident.incident_ref == "LEGACY-2020-001"))
    assert incident is not None
    assert incident.reporting_officer == "Historical Synthetic Registrar"
    assert incident.registered_by_id == actors["users"]["officer"].id
    assert incident.is_confirmed_fraud is False
    assert db.scalar(select(func.count(IncidentStatusHistory.id)).where(IncidentStatusHistory.incident_id == incident.id)) == 1
    assert db.scalar(select(func.count(AuditLog.id)).where(AuditLog.action == "INCIDENT_IMPORTED")) == 1

    detail = client.get(f"/api/incidents/{incident.id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["imported_from_excel"] is True
    assert detail.json()["import_batch_id"]
    assert detail.json()["import_source_row"] == 2
    assert detail.json()["import_missing_fields"]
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
    assert blocked.status_code == 201
    assert blocked.json()["rejected_count"] == 1
    assert blocked.json()["imported_count"] == 0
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


def test_import_preserves_missing_currency_as_incomplete_without_override(client, actors):
    headers = actors["headers"]["officer"]
    response = _upload(client, "/api/incidents/import/preview", headers, _csv_row(), extra={})
    assert response.status_code == 200
    assert response.json()["incomplete_rows"] == 1
    assert response.json()["rejected_rows"] == 0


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


def test_import_detects_common_alternative_column_names(client, actors):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Incident Reference", "Date of Detection", "Reporting Channel", "Fraud Category", "Summary", "Loss Amount", "Recovered Amount", "Currency Code"])
    writer.writerow(["ALT-HEADER-001", "2020-04-15", "Branch", "Card Linkage Change", "SYNTHETIC alternative headers", "100", "25", "ETB"])
    response = _upload(client, "/api/incidents/import/preview", actors["headers"]["officer"], output.getvalue().encode(), extra={})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["rows"][0]["incident_id"] == "ALT-HEADER-001"
    assert body["rows"][0]["detection_date"] == "2020-04-15"
    assert body["rows"][0]["fraud_category"] == "Card Linkage Change"
    assert {column["header"]: column["mapped_field"] for column in body["columns"]}["Loss Amount"] == "financial_loss"


def test_import_allows_manual_mapping_and_requires_confirmation_for_unmapped_source_data(client, actors, db):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Old Ref", "When Detected", "Classification", "Narrative", "Loss ETB", "Officer Notes"])
    writer.writerow(["MANUAL-MAP-001", "2020-04-15", "Card Linkage Change", "SYNTHETIC manually mapped", "100", "Synthetic extra value"])
    mapping = {"0": "incident_ref", "1": "date_detected", "2": "category", "3": "brief_description", "4": "financial_loss", "5": None}
    content = output.getvalue().encode()
    form = {"currency_override": "ETB", "column_mapping": json.dumps(mapping)}
    preview = _upload(client, "/api/incidents/import/preview", actors["headers"]["officer"], content, extra=form)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["rows"][0]["incident_id"] == "MANUAL-MAP-001"
    assert "Officer Notes" in body["ignored_columns"]
    assert body["rows"][0]["outcome"] == "incomplete"
    assert body["rows"][0]["source_values"]["financial_loss"] == "100"
    assert body["result_rows"][0]["source_values"] == {}

    duplicate_mapping = {**mapping, "1": "incident_ref"}
    duplicate_response = _upload(client, "/api/incidents/import/preview", actors["headers"]["officer"], content, extra={
        "currency_override": "ETB", "column_mapping": json.dumps(duplicate_mapping),
    })
    assert duplicate_response.status_code == 422
    assert "Map only one source column" in duplicate_response.json()["detail"]

    mismatched_preview = _upload(client, "/api/incidents/import", actors["headers"]["officer"], content, extra={
        **form, "accept_ignored_columns": "true", "preview_fingerprint": "0" * 64,
    })
    assert mismatched_preview.status_code == 409
    assert "Preview it again" in mismatched_preview.json()["detail"]

    rejected_commit = _upload(client, "/api/incidents/import", actors["headers"]["officer"], content, extra={**form, "accept_ignored_columns": "false"})
    assert rejected_commit.status_code == 422
    accepted_commit = _upload(client, "/api/incidents/import", actors["headers"]["officer"], content, extra={**form, "accept_ignored_columns": "true"})
    assert accepted_commit.status_code == 201, accepted_commit.text
    assert accepted_commit.json()["incident_ids"] == ["MANUAL-MAP-001"]
    assert accepted_commit.json()["rows"][0]["source_values"] == {}
    incident = db.scalar(select(Incident).where(Incident.incident_ref == "MANUAL-MAP-001"))
    assert incident is not None
    assert incident.date_detected == date(2020, 4, 15)
    assert incident.brief_description == "SYNTHETIC manually mapped"
    assert db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == incident.id)).actual_loss == Decimal("100.00")


def test_import_reports_ambiguous_duplicate_header_suggestions_for_manual_resolution(client, actors):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Incident ID", "Incident Reference", "Fraud Category", "Brief Description"])
    writer.writerow(["AMBIGUOUS-001", "SHOULD-NOT-CHOOSE", "Card Linkage Change", "SYNTHETIC ambiguity"])
    response = _upload(client, "/api/incidents/import/preview", actors["headers"]["officer"], output.getvalue().encode(), extra={})
    assert response.status_code == 200, response.text
    refs = [column for column in response.json()["columns"] if column["suggested_field"] == "incident_ref"]
    assert len(refs) == 2
    assert all(column["mapped_field"] is None and column["confidence"] == "ambiguous" for column in refs)


def test_partial_import_commits_valid_rows_and_returns_row_level_rejections(client, actors, db):
    headers = actors["headers"]["officer"]
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(HEADERS)
    writer.writerow(["LEGACY-MIXED-001", "2020-04-15", "Branch", "Card Linkage Change", "", "High",
                     "SYNTHETIC valid row", "100", "25", "75", "", "Closed", "Synthetic Registrar"])
    writer.writerow(["LEGACY-MIXED-002", "not-a-date", "Branch", "Card Linkage Change", "", "High",
                     "SYNTHETIC invalid row", "100", "25", "75", "", "Closed", "Synthetic Registrar"])
    response = _upload(client, "/api/incidents/import", headers, output.getvalue().encode(), extra={
        "currency_override": "ETB", "accept_ignored_columns": "false",
    })
    assert response.status_code == 201, response.text
    result = response.json()
    assert (result["imported_count"], result["complete_count"], result["incomplete_count"], result["rejected_count"]) == (1, 1, 0, 1)
    assert result["rows"][0]["outcome"] == "complete"
    assert result["rows"][1]["outcome"] == "rejected"
    assert any("Detection Date" in reason for reason in result["rows"][1]["reasons"])
    assert db.scalar(select(func.count(Incident.id))) == 1


def test_incomplete_row_preserves_nulls_and_can_be_completed_without_submission_bypass(client, actors, db):
    headers = actors["headers"]["officer"]
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(HEADERS)
    writer.writerow(["LEGACY-INCOMPLETE-001", "", "", "", "", "", "", "", "", "", "", "", "Synthetic Source Registrar"])
    content = output.getvalue().encode()
    preview = _upload(client, "/api/incidents/import/preview", headers, content, extra={})
    assert preview.status_code == 200, preview.text
    assert preview.json()["incomplete_rows"] == 1
    assert preview.json()["rejected_rows"] == 0

    response = _upload(client, "/api/incidents/import", headers, content, extra={
        "currency_override": "", "accept_ignored_columns": "false",
    })
    assert response.status_code == 201, response.text
    assert response.json()["incomplete_count"] == 1
    incident = db.scalar(select(Incident).where(Incident.incident_ref == "LEGACY-INCOMPLETE-001"))
    assert incident is not None
    assert incident.incident_date is None and incident.date_detected is None
    assert incident.fraud_type_id is None and incident.status_id is None
    assert incident.brief_description is None and incident.branch_id is None and incident.external_reference is None
    assert db.scalar(select(func.count(IncidentStatusHistory.id)).where(IncidentStatusHistory.incident_id == incident.id)) == 0
    incomplete_list = client.get("/api/incidents?incomplete_imports=true", headers=headers)
    assert incomplete_list.status_code == 200
    assert incomplete_list.json()["total"] == 1
    detail = client.get(f"/api/incidents/{incident.id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["imported_from_excel"] is True
    assert detail.json()["import_source_row"] == 2
    assert "financial_loss" in detail.json()["import_missing_fields"]
    imported_event = db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_IMPORTED"))
    assert imported_event.user_id == actors["users"]["officer"].id
    assert imported_event.new_value["source_row"] == 2
    assert len(imported_event.new_value["source_file_sha256"]) == 64
    assert imported_event.new_value["batch_id"]
    assert imported_event.new_value["outcome"] == "incomplete"
    batch_event = db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_IMPORT_COMPLETED"))
    assert batch_event.new_value["source_column_mapping"]

    submitted = client.post(f"/api/incidents/{incident.id}/submit", headers=headers)
    assert submitted.status_code == 422
    assert "Only a draft" in submitted.json()["detail"]

    category = db.scalar(select(FraudType).where(FraudType.name == "Card Linkage Change"))
    patch = client.patch(f"/api/incidents/{incident.id}", headers=headers, json={
        "date_detected": "2020-04-15", "fraud_category_id": str(category.id), "severity": "High",
        "brief_description": "Completed synthetic historical incident", "amount_involved": "0.00",
        "financial_loss": "100.00", "amount_recovered": "25.00", "currency": "ETB",
    })
    assert patch.status_code == 200, patch.text
    assert patch.json()["date_detected"] == "2020-04-15"
    assert patch.json()["financial_loss"] == "100.00"
    assert db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == incident.id)).currency == "ETB"
    assert db.scalar(select(func.count(AuditLog.id)).where(
        AuditLog.action == "INCIDENT_UPDATED", AuditLog.record_ref == incident.incident_ref,
    )) == 1

    submitted = client.post(f"/api/incidents/{incident.id}/submit", headers=headers)
    assert submitted.status_code == 422
    assert "Only a draft" in submitted.json()["detail"]

    draft = db.scalar(select(IncidentStatus).where(IncidentStatus.name == "Draft"))
    assigned = client.post(f"/api/incidents/{incident.id}/status", headers=actors["headers"]["manager"], json={
        "status_id": str(draft.id), "reason": "Synthetic test: place imported record into EFM draft workflow",
    })
    assert assigned.status_code == 200, assigned.text
    submitted = client.post(f"/api/incidents/{incident.id}/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text
    complete_list = client.get("/api/incidents?incomplete_imports=true", headers=headers)
    assert complete_list.status_code == 200
    assert complete_list.json()["total"] == 0


def test_duplicate_source_record_is_rejected_without_overwriting_existing_record(client, actors, db):
    headers = actors["headers"]["officer"]
    first = _upload(client, "/api/incidents/import", headers, _csv_row(), extra={
        "currency_override": "ETB", "accept_ignored_columns": "false",
    })
    assert first.status_code == 201
    before = db.scalar(select(Incident).where(Incident.incident_ref == "LEGACY-2020-001"))
    old_description = before.brief_description
    duplicate = _upload(client, "/api/incidents/import", headers, _csv_row(incident_id="LEGACY-2020-001", net_loss="75.00"))
    assert duplicate.status_code == 201
    assert duplicate.json()["rejected_count"] == 1
    assert db.scalar(select(func.count(Incident.id))) == 1
    assert db.scalar(select(Incident).where(Incident.incident_ref == "LEGACY-2020-001")).brief_description == old_description
