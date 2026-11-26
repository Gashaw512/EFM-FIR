"""Pure unit tests for the synthetic-only intelligence parser and answer builder."""
from io import BytesIO, StringIO
import csv

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from openpyxl import Workbook
from types import SimpleNamespace

from app.api.deps import AuthContext, get_auth_context
from app.api.intelligence_demo import _require, router
from app.db.session import get_db
from app.services.intelligence_demo import (
    SYNTHETIC_COLUMNS,
    compare_synthetic_sources,
    import_clari5_synthetic_report,
    knowledge_answer,
)


class AuditOnlyDatabase:
    """Capture audit additions without connecting to or mutating any database."""
    def __init__(self):
        self.added = []
        self.commits = 0

    def add(self, record):
        self.added.append(record)

    def commit(self):
        self.commits += 1


def api_client(permissions):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    audit_db = AuditOnlyDatabase()
    user = SimpleNamespace(id="synthetic-test-user", full_name="Synthetic Test User")
    auth = AuthContext(user=user, permissions=set(permissions), jti="synthetic-jti", token_expires_at=None)
    app.dependency_overrides[get_auth_context] = lambda: auth
    app.dependency_overrides[get_db] = lambda: audit_db
    return TestClient(app), audit_db


def sample_csv(rows=None):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(SYNTHETIC_COLUMNS)
    writer.writerows(rows or [["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", "485000.00", "ETB", "Reviewed"]])
    return stream.getvalue().encode()


def test_deterministic_answer_has_citations_and_keeps_currencies_separate():
    result = knowledge_answer("Summarize the confirmed incidents and financial loss", can_view_records=True)
    assert result["mode"] == "deterministic_demo"
    assert "no AI model used" in result["mode_label"]
    assert result["record_count"] == len(result["citations"]) == 6
    assert set(result["calculation"]["currencies"]) == {"ETB", "USD"}
    assert "not combined" in result["answer"]


def test_oversight_answer_hides_record_level_references():
    result = knowledge_answer("Summarize incidents", can_view_records=False)
    assert result["record_count"] == 6
    assert result["citations"] == []


def test_csv_import_aggregates_each_currency_and_never_calls_alerts_fraud():
    report = import_clari5_synthetic_report(sample_csv(), "synthetic.csv")
    assert report["counts"] == {"accepted_rows": 1, "rejected_rows": 0, "alerts": 6, "report_rows": 1}
    assert report["aggregates_by_currency"] == [{"currency": "ETB", "alert_count": 6, "amount_under_monitoring": "485,000.00"}]
    assert "not confirmed loss or confirmed fraud" in report["summary"]
    comparison = compare_synthetic_sources(report)
    assert comparison["efm_source"]["label"] == "Confirmed synthetic EFM-FIR incidents"
    assert "does not prove" in comparison["interpretation"]


def test_mixed_csv_rows_are_isolated_with_row_level_rejection():
    rows = [
        ["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", "485000.00", "ETB", "Reviewed"],
        ["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-002", "bad-date", "Unknown", "Mobile Banking", "x", "4", "ETB", "Reviewed"],
    ]
    report = import_clari5_synthetic_report(sample_csv(rows), "sample.csv")
    assert report["counts"]["accepted_rows"] == 1
    assert report["rejected_rows"][0]["row"] == 3
    assert len(report["rejected_rows"][0]["reasons"]) >= 3


def test_non_synthetic_or_wrong_headers_are_rejected():
    row = ["PRODUCTION", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", "485000.00", "ETB", "Reviewed"]
    result = import_clari5_synthetic_report(sample_csv([row]), "sample.csv")
    assert result["counts"]["accepted_rows"] == 0
    assert "not marked SYNTHETIC" in result["rejected_rows"][0]["reasons"][0]
    with pytest.raises(ValueError, match="columns must exactly match"):
        import_clari5_synthetic_report(b"production,customer,account\n", "wrong.csv")


def test_xlsx_sample_is_supported_without_saving_uploaded_workbook():
    book = Workbook()
    sheet = book.active
    sheet.append(list(SYNTHETIC_COLUMNS))
    sheet.append(["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-003", "2026-03-10", "Card activity", "ATM/POS", 2, 840.0, "USD", "Escalated"])
    stream = BytesIO()
    book.save(stream)
    result = import_clari5_synthetic_report(stream.getvalue(), "sample.xlsx")
    assert result["counts"]["accepted_rows"] == 1
    assert result["aggregates_by_currency"][0]["currency"] == "USD"
    assert result["aggregates_by_currency"][0]["amount_under_monitoring"] == "840.00"


def test_invalid_file_size_and_question_are_rejected():
    with pytest.raises(ValueError, match="non-empty"):
        import_clari5_synthetic_report(b"", "x.csv")
    with pytest.raises(ValueError, match="question"):
        knowledge_answer(" ", can_view_records=True)


def test_existing_permission_gate_allows_only_explicit_capabilities():
    _require(SimpleNamespace(permissions={"incident.view"}), "incident.view", "incident.oversight.view")
    with pytest.raises(HTTPException) as denied:
        _require(SimpleNamespace(permissions={"indicator.search"}), "incident.view", "incident.oversight.view")
    assert denied.value.status_code == 403


def test_api_denies_missing_permissions_without_audit_or_processing():
    client, audit_db = api_client({"indicator.search"})
    assert client.post("/api/intelligence-demo/query", json={"question": "Summarize incidents"}).status_code == 403
    response = client.post("/api/intelligence-demo/clari5-report", files={"file": ("x.csv", sample_csv(), "text/csv")})
    assert response.status_code == 403
    assert audit_db.added == []


def test_api_requires_authentication_and_protects_sample_downloads():
    app = FastAPI()
    app.include_router(router, prefix="/api")
    audit_db = AuditOnlyDatabase()
    app.dependency_overrides[get_db] = lambda: audit_db
    client = TestClient(app)
    assert client.post("/api/intelligence-demo/query", json={"question": "Summarize incidents"}).status_code == 401
    assert client.get("/api/intelligence-demo/sample-report.csv").status_code == 401

    reader, _ = api_client({"incident.view"})
    assert reader.get("/api/intelligence-demo/sample-report.csv").status_code == 403
    analyst, _ = api_client({"report.view"})
    xlsx = analyst.get("/api/intelligence-demo/sample-report.xlsx")
    assert xlsx.status_code == 200
    assert xlsx.content.startswith(b"PK")


def test_authorized_api_query_and_upload_write_only_minimal_audit_events():
    client, audit_db = api_client({"incident.view", "report.view"})
    answer = client.post("/api/intelligence-demo/query", json={"question": "Summarize synthetic confirmed incidents"})
    assert answer.status_code == 200
    assert len(answer.json()["citations"]) == 6
    upload = client.post("/api/intelligence-demo/clari5-report", files={"file": ("synthetic.csv", sample_csv(), "text/csv")})
    assert upload.status_code == 200
    assert upload.json()["counts"]["accepted_rows"] == 1
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(SYNTHETIC_COLUMNS))
    sheet.append(["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-003", "2026-03-10", "Card activity", "ATM/POS", 2, 840, "USD", "Escalated"])
    workbook_bytes = BytesIO()
    workbook.save(workbook_bytes)
    xlsx_upload = client.post("/api/intelligence-demo/clari5-report", files={"file": ("synthetic.xlsx", workbook_bytes.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert xlsx_upload.status_code == 200
    assert xlsx_upload.json()["aggregates_by_currency"] == [{"currency": "USD", "alert_count": 2, "amount_under_monitoring": "840.00"}]
    # The fake persistence adapter records only the existing audit model; no incident/report model is written.
    assert len(audit_db.added) == audit_db.commits == 3
    assert all(record.record_type == "intelligence_demo" for record in audit_db.added)
    assert all("question text" in (record.details or "") or "file and row contents not retained" in (record.details or "") for record in audit_db.added)
    assert "synthetic.csv" not in str(upload.json())


def test_api_rejects_invalid_csv_xlsx_oversized_and_whitespace_question():
    client, _audit_db = api_client({"incident.view", "report.view"})
    assert client.post("/api/intelligence-demo/query", json={"question": "   "}).status_code == 422
    invalid_csv = client.post("/api/intelligence-demo/clari5-report", files={"file": ("bad.csv", b"customer,account\n", "text/csv")})
    invalid_xlsx = client.post("/api/intelligence-demo/clari5-report", files={"file": ("bad.xlsx", b"not-a-workbook", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    oversized = client.post("/api/intelligence-demo/clari5-report", files={"file": ("large.csv", b"x" * 1_000_001, "text/csv")})
    assert invalid_csv.status_code == invalid_xlsx.status_code == oversized.status_code == 422
    assert "columns" in invalid_csv.json()["detail"]
    assert "supported synthetic report" in invalid_xlsx.json()["detail"]


def test_rejected_sensitive_like_cell_is_not_echoed_or_audited():
    secret_sentinel = "SYNTHETIC-CONFIDENTIAL-TEST-CELL-98765"
    row = ["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-25", "Digital channel activity", "Mobile Banking", "6", secret_sentinel, "ETB", "Reviewed"]
    client, audit_db = api_client({"report.view"})
    response = client.post("/api/intelligence-demo/clari5-report", files={"file": ("synthetic.csv", sample_csv([row]), "text/csv")})
    assert response.status_code == 200
    assert secret_sentinel not in response.text
    assert audit_db.added[0].new_value == {"accepted_rows": 0, "rejected_rows": 1}
