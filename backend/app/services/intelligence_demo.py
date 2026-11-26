"""Synthetic-only EFM Intelligence prototype. No application or Clari5 records are queried."""
from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from openpyxl import load_workbook

MAX_FILE_BYTES = 1_000_000
MAX_ROWS = 500
SYNTHETIC_COLUMNS = (
    "synthetic_data_flag", "report_reference", "source_alert_reference", "report_date",
    "scenario", "channel", "alert_count", "amount_under_monitoring", "currency", "alert_status",
)
SYNTHETIC_CURRENCIES = {"ETB", "USD", "EUR"}
SCENARIOS = {"Account takeover", "Card activity", "Digital channel activity", "Unusual transfer"}
CHANNELS = {"ATM/POS", "CBS", "Mobile Banking", "Branch"}
ALERT_STATUSES = {"Open", "Reviewed", "Closed", "Escalated"}
APPROVED_SYNTHETIC_ROWS = {
    "C5-SYN-ALT-001": ("C5-SYN-RPT-2026-Q1", "2026-01-25", "Digital channel activity", "Mobile Banking", 6, Decimal("485000.00"), "ETB", "Reviewed"),
    "C5-SYN-ALT-002": ("C5-SYN-RPT-2026-Q1", "2026-02-13", "Unusual transfer", "CBS", 4, Decimal("73000.00"), "ETB", "Open"),
    "C5-SYN-ALT-003": ("C5-SYN-RPT-2026-Q1", "2026-03-10", "Card activity", "ATM/POS", 2, Decimal("840.00"), "USD", "Escalated"),
}

# Deliberately synthetic records, fixed in source, and independent of the live database.
EFM_SYNTHETIC_RECORDS: tuple[dict[str, Any], ...] = (
    {"reference": "SYN-EFM-001", "date": date(2026, 1, 18), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "ETB", "financial_loss": Decimal("125000.00"), "region": "Addis Ababa", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-002", "date": date(2026, 2, 6), "category": "Card fraud", "method": "Card activity", "channel": "ATM/POS", "currency": "ETB", "financial_loss": Decimal("42000.00"), "region": "Amhara", "department": "Card Services", "confirmed": True},
    {"reference": "SYN-EFM-003", "date": date(2026, 2, 19), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "USD", "financial_loss": Decimal("310.00"), "region": "Addis Ababa", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-004", "date": date(2026, 3, 3), "category": "Payment fraud", "method": "Unusual transfer", "channel": "CBS", "currency": "ETB", "financial_loss": Decimal("87000.00"), "region": "Oromia", "department": "Operations", "confirmed": True},
    {"reference": "SYN-EFM-005", "date": date(2026, 3, 22), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "ETB", "financial_loss": Decimal("66000.00"), "region": "Addis Ababa", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-006", "date": date(2026, 4, 11), "category": "Card fraud", "method": "Card activity", "channel": "ATM/POS", "currency": "ETB", "financial_loss": Decimal("15000.00"), "region": "Amhara", "department": "Card Services", "confirmed": True},
    {"reference": "SYN-EFM-007", "date": date(2026, 5, 2), "category": "Payment fraud", "method": "Unusual transfer", "channel": "CBS", "currency": "ETB", "financial_loss": Decimal("51000.00"), "region": "Oromia", "department": "Operations", "confirmed": True},
    {"reference": "SYN-EFM-008", "date": date(2026, 5, 27), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "ETB", "financial_loss": Decimal("92000.00"), "region": "Sidama", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-009", "date": date(2026, 6, 14), "category": "Card fraud", "method": "Card activity", "channel": "ATM/POS", "currency": "USD", "financial_loss": Decimal("780.00"), "region": "Addis Ababa", "department": "Card Services", "confirmed": True},
    {"reference": "SYN-EFM-010", "date": date(2026, 6, 30), "category": "Payment fraud", "method": "Unusual transfer", "channel": "CBS", "currency": "ETB", "financial_loss": Decimal("113000.00"), "region": "Oromia", "department": "Operations", "confirmed": True},
    {"reference": "SYN-EFM-011", "date": date(2026, 7, 8), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "ETB", "financial_loss": Decimal("88000.00"), "region": "Addis Ababa", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-012", "date": date(2026, 7, 22), "category": "Payment fraud", "method": "Unusual transfer", "channel": "CBS", "currency": "ETB", "financial_loss": Decimal("47000.00"), "region": "Amhara", "department": "Operations", "confirmed": True},
    {"reference": "SYN-EFM-013", "date": date(2026, 8, 4), "category": "Card fraud", "method": "Card activity", "channel": "ATM/POS", "currency": "ETB", "financial_loss": Decimal("39000.00"), "region": "Oromia", "department": "Card Services", "confirmed": True},
    {"reference": "SYN-EFM-014", "date": date(2026, 8, 19), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "ETB", "financial_loss": Decimal("73000.00"), "region": "Sidama", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-015", "date": date(2026, 9, 2), "category": "Payment fraud", "method": "Unusual transfer", "channel": "CBS", "currency": "EUR", "financial_loss": Decimal("125.00"), "region": "Addis Ababa", "department": "Finance", "confirmed": True},
    {"reference": "SYN-EFM-016", "date": date(2026, 9, 24), "category": "Card fraud", "method": "Card activity", "channel": "ATM/POS", "currency": "ETB", "financial_loss": Decimal("58000.00"), "region": "Amhara", "department": "Card Services", "confirmed": True},
    {"reference": "SYN-EFM-017", "date": date(2026, 10, 6), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "ETB", "financial_loss": Decimal("104000.00"), "region": "Addis Ababa", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-018", "date": date(2026, 10, 18), "category": "Payment fraud", "method": "Unusual transfer", "channel": "CBS", "currency": "ETB", "financial_loss": Decimal("63000.00"), "region": "Oromia", "department": "Operations", "confirmed": True},
    {"reference": "SYN-EFM-019", "date": date(2026, 11, 2), "category": "Card fraud", "method": "Card activity", "channel": "ATM/POS", "currency": "ETB", "financial_loss": Decimal("27000.00"), "region": "Addis Ababa", "department": "Card Services", "confirmed": True},
    {"reference": "SYN-EFM-020", "date": date(2026, 11, 10), "category": "Digital channel fraud", "method": "Account takeover", "channel": "Mobile Banking", "currency": "ETB", "financial_loss": Decimal("119000.00"), "region": "Sidama", "department": "Digital Banking", "confirmed": True},
    {"reference": "SYN-EFM-021", "date": date(2026, 11, 17), "category": "Payment fraud", "method": "Unusual transfer", "channel": "CBS", "currency": "ETB", "financial_loss": Decimal("81000.00"), "region": "Amhara", "department": "Operations", "confirmed": True},
    {"reference": "SYN-EFM-022", "date": date(2026, 11, 24), "category": "Card fraud", "method": "Card activity", "channel": "ATM/POS", "currency": "ETB", "financial_loss": Decimal("34000.00"), "region": "Oromia", "department": "Card Services", "confirmed": True},
)


def _money(value: Decimal) -> str:
    return f"{value:,.2f}"


def knowledge_answer(question: str, *, can_view_records: bool) -> dict[str, Any]:
    """Answer a small set of natural-language retrieval questions using deterministic facts."""
    clean = " ".join(question.split())
    if not clean or len(clean) > 500:
        raise ValueError("Enter a question of 1 to 500 characters.")
    records = [r for r in EFM_SYNTHETIC_RECORDS if r["confirmed"]]
    category_counts = Counter(r["category"] for r in records)
    method_counts = Counter(r["method"] for r in records)
    currency_totals: dict[str, Decimal] = defaultdict(Decimal)
    for record in records:
        currency_totals[record["currency"]] += record["financial_loss"]

    if "categor" in clean.casefold():
        rows = sorted(category_counts.items(), key=lambda item: (-item[1], item[0]))
        answer = "Synthetic confirmed incident counts by category: " + "; ".join(f"{name}: {count}" for name, count in rows) + "."
    elif "method" in clean.casefold() or "similar" in clean.casefold():
        rows = sorted(method_counts.items(), key=lambda item: (-item[1], item[0]))
        answer = "Recorded synthetic methods: " + "; ".join(f"{name}: {count}" for name, count in rows) + ". Similarity indicates shared recorded wording only, not causation."
    elif "loss" in clean.casefold() or "financial" in clean.casefold() or "exposure" in clean.casefold():
        answer = "Synthetic confirmed financial loss by original currency: " + "; ".join(f"{currency} { _money(total) }" for currency, total in sorted(currency_totals.items())) + ". Amounts are not combined across currencies."
    else:
        answer = f"The synthetic EFM-FIR fixture contains {len(records)} confirmed incidents from {min(r['date'] for r in records).isoformat()} through {max(r['date'] for r in records).isoformat()}. Categories: " + "; ".join(f"{name}: {count}" for name, count in sorted(category_counts.items())) + "."

    citations = ([{"source": "Synthetic EFM-FIR fixture", "reference": r["reference"], "date": r["date"].isoformat(), "record_type": "Confirmed incident"} for r in records]
                 if can_view_records else [])
    return {
        "answer": answer,
        "mode": "deterministic_demo",
        "mode_label": "Deterministic demonstration · no AI model used",
        "source": "Synthetic EFM-FIR fixture",
        "retrieved_at": datetime.now(UTC).isoformat(),
        "record_count": len(records),
        "citations": citations,
        "calculation": {"definition": "Count of confirmed synthetic fixture records; financial loss is summed by currency.", "currencies": {key: _money(value) for key, value in sorted(currency_totals.items())}},
        "limitation": "This demonstration uses synthetic fixed records. It does not retrieve, summarize, or change real EFM-FIR records.",
    }


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    return str(value).strip()


def _parse_rows(data: bytes, filename: str) -> tuple[list[list[str]], str]:
    if not data or len(data) > MAX_FILE_BYTES:
        raise ValueError("Upload a non-empty synthetic report no larger than 1 MB.")
    suffix = filename.casefold().rsplit(".", 1)[-1] if "." in filename else ""
    try:
        if suffix == "csv":
            text = data.decode("utf-8-sig")
            reader = csv.reader(io.StringIO(text))
            rows = []
            for row in reader:
                rows.append(row)
                if len(rows) > MAX_ROWS + 1:
                    raise ValueError(f"The synthetic report may contain at most {MAX_ROWS} data rows.")
        elif suffix == "xlsx":
            book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            try:
                rows = []
                for row in book.active.iter_rows(values_only=True):
                    rows.append([_cell_text(cell) for cell in row])
                    if len(rows) > MAX_ROWS + 1:
                        raise ValueError(f"The synthetic report may contain at most {MAX_ROWS} data rows.")
            finally:
                book.close()
        else:
            raise ValueError("Use a CSV or XLSX synthetic report.")
    except Exception as exc:
        if isinstance(exc, ValueError) and "at most" in str(exc):
            raise
        if isinstance(exc, ValueError) and str(exc).startswith("Use a CSV"):
            raise
        raise ValueError("The file could not be read as a supported synthetic report.") from None
    if not rows:
        raise ValueError("The report has no header row.")
    return rows, hashlib.sha256(data).hexdigest()


def import_clari5_synthetic_report(data: bytes, filename: str) -> dict[str, Any]:
    """Parse a strict synthetic Clari5 summary file in memory; never persists the upload."""
    rows, checksum = _parse_rows(data, filename)
    header = [str(value).strip() for value in rows[0]]
    if tuple(header) != SYNTHETIC_COLUMNS:
        raise ValueError("Report columns must exactly match the documented synthetic sample format and order.")
    if len(rows) - 1 > MAX_ROWS:
        raise ValueError(f"The synthetic report may contain at most {MAX_ROWS} data rows.")

    valid: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for excel_row, raw in enumerate(rows[1:], start=2):
        if len(raw) != len(SYNTHETIC_COLUMNS):
            rejected.append({"row": excel_row, "reference": None, "reasons": ["Row has a different number of columns than the approved sample format."]})
            continue
        row = dict(zip(SYNTHETIC_COLUMNS, [str(value).strip() for value in raw], strict=True))
        reasons: list[str] = []
        if row["synthetic_data_flag"] != "SYNTHETIC":
            reasons.append("Row is not marked SYNTHETIC.")
        if not re.fullmatch(r"C5-SYN-RPT-[A-Z0-9-]{3,40}", row["report_reference"]):
            reasons.append("Report reference is invalid for the synthetic demonstration format.")
        if not re.fullmatch(r"C5-SYN-[A-Z0-9-]{3,40}", row["source_alert_reference"]):
            reasons.append("Alert reference is invalid for the synthetic demonstration format.")
        if row["source_alert_reference"] in seen:
            reasons.append("Duplicate synthetic alert reference in this upload.")
        seen.add(row["source_alert_reference"])
        try:
            report_day = date.fromisoformat(row["report_date"])
            if report_day.isoformat() != row["report_date"]:
                raise ValueError
        except ValueError:
            report_day = None
            reasons.append("Report date must use YYYY-MM-DD.")
        if row["scenario"] not in SCENARIOS:
            reasons.append("Scenario is not in the approved synthetic sample values.")
        if row["channel"] not in CHANNELS:
            reasons.append("Channel is not in the approved synthetic sample values.")
        if row["alert_status"] not in ALERT_STATUSES:
            reasons.append("Alert status is not in the approved synthetic sample values.")
        if row["currency"] not in SYNTHETIC_CURRENCIES:
            reasons.append("Currency must be ETB, USD, or EUR in the synthetic sample.")
        try:
            count = int(row["alert_count"])
            if count < 0:
                raise ValueError
        except ValueError:
            count = 0
            reasons.append("Alert count must be a non-negative whole number.")
        try:
            amount = Decimal(row["amount_under_monitoring"].replace(",", ""))
            if not amount.is_finite() or amount < 0 or amount.as_tuple().exponent < -2:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            amount = Decimal("0")
            reasons.append("Amount under monitoring must be a non-negative decimal with at most two decimal places.")
        approved = APPROVED_SYNTHETIC_ROWS.get(row["source_alert_reference"])
        if approved and not reasons and (row["report_reference"], row["report_date"], row["scenario"], row["channel"], count, amount, row["currency"], row["alert_status"]) != approved:
            reasons.append("Row values do not match the approved synthetic sample record for this alert reference.")
        elif not approved:
            reasons.append("Alert reference is not part of the approved synthetic sample set.")
        if reasons:
            rejected.append({"row": excel_row, "reference": row["source_alert_reference"] or None, "reasons": reasons})
            continue
        valid.append({**row, "source_row": excel_row, "report_day": report_day.isoformat(), "alert_count_value": count, "amount_value": amount})

    count_by_status = Counter(row["alert_status"] for row in valid)
    currencies: dict[str, dict[str, Decimal]] = defaultdict(lambda: {"amount": Decimal("0"), "alerts": Decimal("0")})
    for row in valid:
        currency = row["currency"]
        currencies[currency]["amount"] += row["amount_value"]
        currencies[currency]["alerts"] += Decimal(row["alert_count_value"])
    aggregates = [{"currency": currency, "alert_count": int(values["alerts"]), "amount_under_monitoring": _money(values["amount"])} for currency, values in sorted(currencies.items())]
    alerts_total = sum(row["alert_count_value"] for row in valid)
    summary = (f"Synthetic Clari5 monitoring report: {len(valid)} valid report rows represent {alerts_total} alerts. "
               + "Amount under monitoring by currency: " + ("; ".join(f"{entry['currency']} {entry['amount_under_monitoring']}" for entry in aggregates) or "no valid values")
               + ". Monitoring amounts are not confirmed loss or confirmed fraud.")
    report_id = "SYN-RPT-" + checksum[:12].upper()
    return {
        "report_id": report_id,
        "source": "Synthetic Clari5 monitoring report",
        "synthetic_only": True,
        "file_checksum_sha256": checksum,
        "imported_at": datetime.now(UTC).isoformat(),
        "mode": "deterministic_demo",
        "mode_label": "Deterministic demonstration · no AI model used",
        "summary": summary,
        "counts": {"accepted_rows": len(valid), "rejected_rows": len(rejected), "alerts": alerts_total, "report_rows": len(rows) - 1},
        "aggregates_by_currency": aggregates,
        "status_counts": dict(sorted(count_by_status.items())),
        "rows": [{"row": row["source_row"], "reference": row["source_alert_reference"], "report_reference": row["report_reference"], "date": row["report_day"], "scenario": row["scenario"], "channel": row["channel"], "alert_count": row["alert_count_value"], "amount_under_monitoring": _money(row["amount_value"]), "currency": row["currency"], "status": row["alert_status"]} for row in valid],
        "rejected_rows": rejected,
        "calculation": {"definition": "Accepted alert counts and amount-under-monitoring are summed within each original currency. No currency conversion is performed.", "currency_totals": {entry["currency"]: entry["amount_under_monitoring"] for entry in aggregates}},
        "limitation": "This is a parser demonstration for synthetic report snapshots only. It does not connect to Clari5, create EFM-FIR incidents, or establish confirmed fraud.",
    }


def compare_synthetic_sources(report: dict[str, Any]) -> dict[str, Any]:
    efm_by_month = Counter(r["date"].strftime("%Y-%m") for r in EFM_SYNTHETIC_RECORDS if r["confirmed"])
    monitor_by_month = Counter(row["date"][:7] for row in report["rows"])
    months = sorted(set(efm_by_month) | set(monitor_by_month))
    return {
        "title": "Separate source populations",
        "efm_source": {"label": "Confirmed synthetic EFM-FIR incidents", "count": len(EFM_SYNTHETIC_RECORDS), "by_month": dict(sorted(efm_by_month.items()))},
        "clari5_source": {"label": "Synthetic Clari5 monitoring report rows", "count": report["counts"]["accepted_rows"], "alert_count": report["counts"]["alerts"], "by_month": dict(sorted(monitor_by_month.items()))},
        "periods": [{"month": month, "confirmed_incidents": efm_by_month[month], "monitoring_report_rows": monitor_by_month[month]} for month in months],
        "retrieved_at": datetime.now(UTC).isoformat(),
        "interpretation": "This side-by-side comparison shows different source populations and measures. A Clari5 alert is not a confirmed fraud incident. Similar timing or wording does not prove a relationship, causation, or equivalence.",
        "sources": [{"source": "Synthetic EFM-FIR fixture", "references": [r["reference"] for r in EFM_SYNTHETIC_RECORDS]}, {"source": "Synthetic Clari5 report upload", "report_reference": report["report_id"], "references": [r["reference"] for r in report["rows"]]}],
    }
