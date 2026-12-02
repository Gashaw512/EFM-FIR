import csv
import io
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest

from app.models import Branch, FraudSubtype, FraudType, Incident, IncidentStatus
from app.services.incident_import import ImportFileError, _date, _decimal_and_currency, _suggest_reference, analyze_import


def _session(*, category=None, subtype=None, status=None, branch=None, existing_refs=()):
    db = Mock()
    values = {
        FraudType: [category] if category else [],
        FraudSubtype: [subtype] if subtype else [],
        IncidentStatus: [status] if status else [],
        Branch: [branch] if branch else [],
        Incident: list(existing_refs),
    }
    db.scalars.side_effect = lambda statement: values.get(statement.column_descriptions[0].get("entity"), [])
    db.scalar.return_value = None
    return db


def _csv(headers, rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def _base_row(**changes):
    values = {
        "Incident ID": "HIST-SYN-001", "Detection Date": "2020-04-15",
        "Fraud Category": "Legacy Digital Fraud", "Fraud Type": "Unauthorized Digital Txn",
        "Severity": "High", "Description": "Synthetic historical import row",
        "Financial Loss": "100.00", "Amount Recovered": "25.00", "Net Loss": "70.00",
        "Currency": "", "Branch Code": "BR-009", "EFM Alert ID": "ALERT-SYN-09",
        "Incident Status": "Escalated To Incident Owner", "Control Gap Identified": "",
    }
    values.update(changes)
    return values


def _content(*rows):
    headers = list(rows[0])
    return _csv(headers, [[row[key] for key in headers] for row in rows])


def test_excel_serial_and_common_dates_are_supported_without_guessing():
    assert _date(45292) == date(2024, 1, 1)
    assert _date("2020/04/15") == date(2020, 4, 15)
    assert _date("15-Apr-2020") == date(2020, 4, 15)
    with pytest.raises(ValueError, match="ambiguous"):
        _date("03/04/2020")
    assert _date("03/04/2020", "DMY") == date(2020, 4, 3)
    assert _date("03/04/2020", "MDY") == date(2020, 3, 4)
    with pytest.raises(ValueError):
        _date("09-AUG-26")  # Two-digit years are not assigned a century automatically.


def test_unknown_historical_references_currency_and_status_are_retained_as_incomplete():
    source = _base_row()
    analysis = analyze_import(_session(), "legacy.csv", _content(source))

    assert analysis.preview.valid_rows == 1
    assert analysis.preview.rejected_rows == 0
    row = analysis.importable_rows[0]
    assert row["currency"] is None
    assert row["category"] is None
    assert row["subtype"] is None
    assert row["status"] is None
    assert row["branch"] is None
    assert row["external_reference"] == "ALERT-SYN-09"
    assert analysis.row_results[0].source_values["category"] == "Legacy Digital Fraud"
    assert analysis.row_results[0].source_net_loss == "70.00"
    assert analysis.row_results[0].net_loss == "75.00"
    assert analysis.row_results[0].net_loss_difference == "-5.00"
    assert analysis.row_results[0].warnings
    assert {"category", "fraud_type", "currency", "status", "branch", "control_gap"}.issubset(row["missing_fields"])


def test_confirmed_mapping_uses_active_references_and_status_is_never_guessed():
    category = FraudType(id=uuid.uuid4(), name="Digital Fraud", code="DIGI", is_active=True)
    subtype = FraudSubtype(id=uuid.uuid4(), fraud_type_id=category.id, name="Unauthorized Digital Transaction", is_active=True)
    status = IncidentStatus(id=uuid.uuid4(), name="Under Investigation", is_active=True)
    branch = Branch(id=uuid.uuid4(), code="BR-009", name="Central Branch", is_active=True)
    source = _base_row(**{
        "Fraud Category": "Legacy Digital Fraud", "Fraud Type": "Unauthorized Digital Txn",
        "Incident Status": "Escalated To Incident Owner", "Branch Code": "BR-009",
    })
    mappings = {
        "category": {"Legacy Digital Fraud": str(category.id)},
        "fraud_type": {"Unauthorized Digital Txn": str(subtype.id)},
        "status": {"Escalated To Incident Owner": str(status.id)},
    }
    analysis = analyze_import(_session(category=category, subtype=subtype, status=status, branch=branch),
                              "legacy.csv", _content(source), "ETB", reference_mappings=mappings)
    imported = analysis.importable_rows[0]
    assert imported["category"] is category
    assert imported["subtype"] is subtype
    assert imported["status"] is status
    assert imported["branch"] is branch
    assert imported["currency"] == "ETB"
    assert analysis.preview.rejected_rows == 0


def test_explicit_subtype_mapping_to_another_category_is_blocked():
    category = FraudType(id=uuid.uuid4(), name="Digital Fraud", code="DIGI", is_active=True)
    other_category = FraudType(id=uuid.uuid4(), name="Card Fraud", code="CARD", is_active=True)
    subtype = FraudSubtype(id=uuid.uuid4(), fraud_type_id=other_category.id, name="Card Cloning", is_active=True)
    source = _base_row(**{"Fraud Category": "Digital Fraud", "Fraud Type": "Card Cloning"})
    analysis = analyze_import(_session(category=category, subtype=subtype), "legacy.csv", _content(source), "ETB",
                              reference_mappings={"fraud_type": {"Card Cloning": str(subtype.id)}})
    assert analysis.preview.rejected_rows == 1
    assert any("different Fraud Category" in error.message for error in analysis.preview.issues)


def test_independent_fraud_category_can_be_used_with_any_active_fraud_type():
    fraud_type = FraudType(id=uuid.uuid4(), name="Guarantee Commission Discrepancy", code="GCD", is_active=True)
    category = FraudSubtype(id=uuid.uuid4(), fraud_type_id=None, name="Internal", is_active=True)
    source = _base_row(**{"Fraud Category": "Guarantee Commission Discrepancy", "Fraud Type": "Internal"})
    analysis = analyze_import(
        _session(category=fraud_type, subtype=category), "legacy.csv", _content(source), "ETB",
        reference_mappings={
            "category": {"Guarantee Commission Discrepancy": str(fraud_type.id)},
            "fraud_type": {"Internal": str(category.id)},
        },
    )
    assert analysis.preview.rejected_rows == 0
    assert analysis.importable_rows[0]["category"] is fraud_type
    assert analysis.importable_rows[0]["subtype"] is category


def test_reference_suggestion_is_review_only_and_inactive_mapping_is_rejected():
    category = FraudType(id=uuid.uuid4(), name="Unauthorized Digital Transaction", code="UDT", is_active=True)
    suggestion = _suggest_reference("Unauthorized Digital Txn", [category])
    assert suggestion and suggestion["id"] == str(category.id)
    source = _base_row(**{"Fraud Category": "Unauthorized Digital Txn"})
    analysis = analyze_import(_session(category=category), "legacy.csv", _content(source), "ETB")
    assert analysis.importable_rows[0]["category"] is None
    assert analysis.row_results[0].suggested_references["category"]["id"] == str(category.id)
    with pytest.raises(ImportFileError, match="inactive reference"):
        analyze_import(_session(), "legacy.csv", _content(source), reference_mappings={
            "category": {"Unauthorized Digital Txn": str(category.id)},
        })


def test_recovery_above_loss_and_malformed_amount_remain_blocking():
    above_loss = _base_row(**{"Amount Recovered": "101.00", "Net Loss": ""})
    analysis = analyze_import(_session(), "legacy.csv", _content(above_loss), "ETB")
    assert analysis.preview.rejected_rows == 1
    malformed = _base_row(**{"Financial Loss": "1,2"})
    analysis = analyze_import(_session(), "legacy.csv", _content(malformed), "ETB")
    assert analysis.preview.rejected_rows == 1
    assert any("valid number" in error.message for error in analysis.preview.issues)


def test_excel_float_rounding_noise_is_normalized_but_extra_precision_is_rejected():
    amount, currency = _decimal_and_currency(12464.569999999998, "Financial Loss")
    assert amount == Decimal("12464.57")
    assert currency is None
    with pytest.raises(ValueError, match="2 decimal places"):
        _decimal_and_currency(12464.575, "Financial Loss")


def test_duplicate_source_ids_warn_and_receive_system_ids_without_losing_source_reference():
    category = FraudType(id=uuid.uuid4(), name="Digital Fraud", code="DIGI", is_active=True)
    first = _base_row(**{"Incident ID": "DUPLICATE-SYN", "Fraud Category": "Digital Fraud"})
    second = _base_row(**{"Incident ID": "DUPLICATE-SYN", "Fraud Category": "Digital Fraud"})
    analysis = analyze_import(_session(category=category), "legacy.csv", _content(first, second), "ETB")

    assert analysis.preview.valid_rows == 2
    assert analysis.preview.rejected_rows == 0
    duplicate = analysis.importable_rows[1]
    assert duplicate["incident_ref"] is None
    assert duplicate["source_incident_ref"] == "DUPLICATE-SYN"
    assert analysis.row_results[1].incident_id is None
    assert analysis.row_results[1].classification == "needs_review"
    assert any("will assign a new ID" in warning for warning in analysis.row_results[1].warnings)
    assert analysis.row_results[1].source_values["incident_ref"] == "DUPLICATE-SYN"
    assert duplicate["source_reference_values"]["incident_id"] == "DUPLICATE-SYN"

    already_registered = _base_row(**{"Incident ID": "ALREADY-REGISTERED", "Fraud Category": "Digital Fraud"})
    existing_analysis = analyze_import(
        _session(category=category, existing_refs=("ALREADY-REGISTERED",)),
        "legacy.csv", _content(already_registered), "ETB",
    )
    assert existing_analysis.preview.rejected_rows == 0
    assert existing_analysis.importable_rows[0]["incident_ref"] is None
    assert existing_analysis.importable_rows[0]["source_incident_ref"] == "ALREADY-REGISTERED"


def test_import_rechecks_existing_source_id_and_allocates_from_selected_fraud_category(monkeypatch):
    from app.api import incidents as incident_api

    fraud_category = FraudType(id=uuid.uuid4(), name="Guarantee Commission Discrepancy", code="GC", is_active=True)
    source_id = "WEG-GC-013"
    db = Mock()
    db.scalar.return_value = uuid.uuid4()
    allocated = []
    monkeypatch.setattr(incident_api.svc, "_allocate_reference", lambda session, category_id: allocated.append(category_id) or "WEG-GC-014")
    assigned, was_collision = incident_api._import_reference(db, {
        "incident_ref": source_id, "category": fraud_category,
    })
    assert assigned == "WEG-GC-014"
    assert was_collision is True
    assert allocated == [fraud_category.id]


def test_import_draft_file_and_edits_persist_for_owner_and_are_hidden_from_other_users():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from app.api import incidents as incident_api
    from app.api.deps import AuthContext, get_auth_context
    from app.db.session import get_db
    from app.models import IncidentImportDraft

    owner_id = uuid.uuid4()
    db = Mock()
    rows = {}
    db.scalar.side_effect = lambda statement: len(rows)
    db.get.side_effect = lambda model, row_id: rows.get(row_id) if model is IncidentImportDraft else None
    def add(row):
        row.id = uuid.uuid4()
        rows[row.id] = row
    db.add.side_effect = add
    db.commit.return_value = None
    db.refresh.side_effect = lambda row: (
        setattr(row, "created_at", datetime.now(UTC)),
        setattr(row, "updated_at", datetime.now(UTC)),
    )
    db.scalars.return_value.all.return_value = []

    app = FastAPI()
    app.include_router(incident_api.router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=owner_id), permissions={"incident.create"}, jti="synthetic-import-draft",
        token_expires_at=datetime.now(UTC),
    )
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    content = b"Incident ID,Description\nSYN-001,Synthetic row\n"
    response = client.post("/api/incidents/import/drafts", files={"file": ("synthetic.csv", content, "text/csv")},
                           data={"state": '{"currencyOverride":"ETB"}'})
    assert response.status_code == 201
    draft = response.json()
    assert draft["filename"] == "synthetic.csv"
    assert draft["state"] == {"currencyOverride": "ETB"}
    assert client.get(f"/api/incidents/import/drafts/{draft['id']}/file").content == content

    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid.uuid4()), permissions={"incident.create"}, jti="other-synthetic-user",
        token_expires_at=datetime.now(UTC),
    )
    assert client.get(f"/api/incidents/import/drafts/{draft['id']}/file").status_code == 404


def test_invalid_date_is_incomplete_with_original_cell_preserved():
    source = _base_row(**{"Detection Date": "03/04/2020"})
    analysis = analyze_import(_session(), "legacy.csv", _content(source), "ETB")
    assert analysis.preview.rejected_rows == 0
    assert analysis.importable_rows[0]["date_detected"] is None
    assert analysis.row_results[0].source_values["date_detected"] == "03/04/2020"
    assert any("ambiguous" in warning for warning in analysis.row_results[0].warnings)


def test_currency_override_only_fills_blank_currency_and_missing_recovery_is_not_zero():
    blank = _base_row(**{"Incident ID": "HIST-SYN-ETB", "Currency": "", "Amount Recovered": ""})
    known = _base_row(**{"Incident ID": "HIST-SYN-USD", "Currency": "USD", "Net Loss": ""})
    analysis = analyze_import(_session(), "legacy.csv", _content(blank, known), "ETB")
    first, second = analysis.importable_rows
    assert first["currency"] == "ETB"
    assert first["amount_recovered"] is None
    assert first["net_loss"] is None
    assert second["currency"] == "USD"
    assert second["financial_loss"] == 100


def test_row_corrections_fix_dates_currency_and_clear_duplicate_ids_for_system_assignment():
    category = FraudType(id=uuid.uuid4(), name="Digital Fraud", code="DIGI", is_active=True)
    first = _base_row(**{"Incident ID": "DUPLICATE-SYN", "Fraud Category": "Digital Fraud", "Detection Date": "09-AUG-26"})
    second = _base_row(**{"Incident ID": "DUPLICATE-SYN", "Fraud Category": "Digital Fraud", "Detection Date": "not-a-date"})
    corrections = {3: {"incident_ref": "", "date_detected": "2026-08-09", "currency": "ETB"}}
    analysis = analyze_import(_session(category=category), "legacy.csv", _content(first, second),
                              row_corrections=corrections)
    assert analysis.preview.rejected_rows == 0
    assert len(analysis.importable_rows) == 2
    corrected = analysis.importable_rows[1]
    assert corrected["incident_ref"] is None
    assert corrected["date_detected"] == date(2026, 8, 9)
    assert corrected["currency"] == "ETB"
    assert analysis.row_results[1].source_values["incident_ref"] == "DUPLICATE-SYN"
    assert analysis.row_results[1].source_values["date_detected"] == "not-a-date"
    assert analysis.row_results[1].applied_corrections["incident_ref"]["corrected"] is None
    assert analysis.row_results[1].applied_corrections["currency"]["corrected"] == "ETB"
    assert analysis.preview.preview_fingerprint != analyze_import(
        _session(category=category), "legacy.csv", _content(first, second)
    ).preview.preview_fingerprint


def test_explicitly_cleared_row_currency_stays_unknown_even_with_file_default():
    source = _base_row(**{"Incident ID": "HIST-SYN-CLEAR-CURRENCY", "Currency": "USD"})
    analysis = analyze_import(
        _session(), "legacy.csv", _content(source), currency_override="ETB",
        row_corrections={2: {"currency": ""}},
    )
    assert analysis.importable_rows[0]["currency"] is None
    assert analysis.row_results[0].applied_corrections["currency"] == {
        "source": "USD", "corrected": None,
    }


def test_row_correction_references_must_be_active_and_subtype_must_match_category():
    category = FraudType(id=uuid.uuid4(), name="Digital Fraud", code="DIGI", is_active=True)
    other = FraudType(id=uuid.uuid4(), name="Card Fraud", code="CARD", is_active=True)
    subtype = FraudSubtype(id=uuid.uuid4(), fraud_type_id=other.id, name="Card Cloning", is_active=True)
    source = _base_row(**{"Fraud Category": "Digital Fraud", "Fraud Type": "Internal"})
    analysis = analyze_import(_session(category=category, subtype=subtype), "legacy.csv", _content(source),
                              row_corrections={2: {"fraud_type": str(subtype.id)}})
    assert analysis.preview.rejected_rows == 1
    assert any("different Fraud Category" in issue.message for issue in analysis.preview.issues)
    with pytest.raises(ImportFileError, match="active EFM-FIR reference"):
        analyze_import(_session(category=category), "legacy.csv", _content(source),
                       row_corrections={2: {"category": str(uuid.uuid4())}})
