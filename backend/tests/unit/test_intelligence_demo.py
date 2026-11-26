"""Pure unit tests for the synthetic-only intelligence parser and answer builder."""
from io import BytesIO, StringIO
import csv

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from types import SimpleNamespace

from app.api.intelligence_demo import _require
from app.services.intelligence_demo import (
    SYNTHETIC_COLUMNS,
    compare_synthetic_sources,
    import_clari5_synthetic_report,
    knowledge_answer,
)


def sample_csv(rows=None):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(SYNTHETIC_COLUMNS)
    writer.writerows(rows or [["SYNTHETIC", "C5-SYN-RPT-2026-Q1", "C5-SYN-ALT-001", "2026-01-18", "Account takeover", "Mobile Banking", "5", "125000.00", "ETB", "Reviewed"]])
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
