"""Preview and import historical incident rows from the approved Excel register shape."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import PurePath
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FraudSubtype, FraudType, Incident, IncidentStatus
from app.schemas.incident_import import ImportIssue, ImportRowPreview, IncidentImportPreview

MAX_IMPORT_ROWS = 5000
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PREVIEW_ROWS = 25
SEVERITIES = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}
CENT = Decimal("0.01")

_HEADER_NAMES = {
    "incidentid": "incident_ref",
    "detectiondate": "date_detected",
    "channel": "channel",
    "fraudcategory": "category",
    "fraudtype": "fraud_type",
    "severity": "severity",
    "incidentbriefdescription": "brief_description",
    "briefdescription": "brief_description",
    "financeloss": "financial_loss",
    "financialloss": "financial_loss",
    "amountrecovered": "amount_recovered",
    "netloss": "net_loss",
    "controlgapidentified": "control_gap",
    "incidentstatus": "status",
    "status": "status",
    "incidentregisteredby": "historical_registrar",
    "registeredby": "historical_registrar",
    "currency": "currency",
}
_REQUIRED_COLUMNS = {
    "incident_ref", "date_detected", "channel", "category", "fraud_type", "severity",
    "brief_description", "financial_loss", "amount_recovered", "net_loss", "control_gap",
    "status", "historical_registrar",
}


class ImportFileError(ValueError):
    pass


@dataclass
class ImportAnalysis:
    preview: IncidentImportPreview
    valid_rows: list[dict[str, Any]]


def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())


def _matrix(filename: str, content: bytes) -> list[list[Any]]:
    suffix = PurePath(filename or "").suffix.casefold()
    try:
        if suffix == ".csv":
            text = content.decode("utf-8-sig")
            return list(csv.reader(io.StringIO(text, newline="")))
        if suffix == ".xlsx":
            formulas = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
            try:
                values = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
                try:
                    formula_rows = formulas.active.iter_rows()
                    value_rows = values.active.iter_rows()
                    header = next(formula_rows, None)
                    next(value_rows, None)
                    if header is None:
                        return []
                    matrix = [[cell.value for cell in header]]
                    for formula_row, cached_row in zip(formula_rows, value_rows):
                        row_values = []
                        for index, cell in enumerate(formula_row):
                            cached = cached_row[index].value if index < len(cached_row) else None
                            if cell.data_type == "f":
                                column = _HEADER_NAMES.get(_key(header[index].value)) if index < len(header) else None
                                if column != "net_loss":
                                    raise ImportFileError("Formula cells are not accepted except for Net Loss. Replace them with calculated values before import.")
                                if cached is None:
                                    raise ImportFileError("Net Loss formula has no saved result. Recalculate and save the workbook before import.")
                                row_values.append(cached)
                            else:
                                row_values.append(cell.value)
                        matrix.append(row_values)
                    return matrix
                finally:
                    values.close()
            finally:
                formulas.close()
    except (UnicodeDecodeError, csv.Error, InvalidFileException, OSError, zipfile.BadZipFile) as exc:
        raise ImportFileError("The uploaded file could not be read as a valid UTF-8 CSV or XLSX workbook.") from exc
    raise ImportFileError("Upload a .xlsx workbook or UTF-8 CSV file.")


def _decimal(value: Any, label: str) -> Decimal:
    if value is None or str(value).strip() == "":
        raise ValueError(f"{label} is required")
    try:
        amount = Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a valid number") from None
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{label} must be zero or greater")
    try:
        valid_precision = amount.quantize(CENT) == amount and amount <= Decimal("9999999999999999.99")
    except InvalidOperation:
        valid_precision = False
    if not valid_precision:
        raise ValueError(f"{label} must have at most 16 whole digits and 2 decimal places")
    return amount


def _date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError("Detection Date must be an Excel date or ISO date (YYYY-MM-DD)") from None


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def analyze_import(db: Session, filename: str, content: bytes, currency_override: str | None = None) -> ImportAnalysis:
    if not content:
        raise ImportFileError("The uploaded file is empty.")
    if len(content) > MAX_FILE_BYTES:
        raise ImportFileError("The file is larger than the 10 MB import limit.")
    matrix = _matrix(filename, content)
    if not matrix:
        raise ImportFileError("The uploaded file has no header row.")

    headers = matrix[0]
    indexes: dict[str, int] = {}
    ignored_columns: list[str] = []
    duplicates: list[str] = []
    for index, header in enumerate(headers):
        normalized = _key(header)
        field = _HEADER_NAMES.get(normalized)
        if field is None:
            if _text(header):
                ignored_columns.append(_text(header))
            continue
        if field in indexes:
            duplicates.append(_text(header))
        indexes[field] = index

    missing = sorted(_REQUIRED_COLUMNS - set(indexes))
    if duplicates:
        raise ImportFileError("Duplicate column headings are not allowed: " + ", ".join(duplicates))
    if missing:
        labels = ", ".join(name.replace("_", " ").title() for name in missing)
        raise ImportFileError("Required columns are missing: " + labels)

    source_rows = []
    for row_number, cells in enumerate(matrix[1:], start=2):
        if not any(_text(value) for value in cells):
            continue
        if len(source_rows) >= MAX_IMPORT_ROWS:
            raise ImportFileError(f"The workbook exceeds the {MAX_IMPORT_ROWS:,} row limit.")
        source_rows.append((row_number, {field: cells[index] if index < len(cells) else None for field, index in indexes.items()}))
    if not source_rows:
        raise ImportFileError("No incident rows were found below the header.")

    override = (currency_override or "").strip().upper() or None
    if override and not re.fullmatch(r"[A-Z]{3}", override):
        raise ImportFileError("Currency override must be a three-letter currency code.")

    categories = {item.name.casefold(): item for item in db.scalars(select(FraudType).where(FraudType.is_active.is_(True)))}
    subtypes = list(db.scalars(select(FraudSubtype).where(FraudSubtype.is_active.is_(True))))
    subtype_map = {(item.fraud_type_id, item.name.casefold()): item for item in subtypes}
    statuses = {item.name.casefold(): item for item in db.scalars(select(IncidentStatus).where(IncidentStatus.is_active.is_(True)))}
    references = [_text(values.get("incident_ref")) for _, values in source_rows]
    existing = set(db.scalars(select(Incident.incident_ref).where(Incident.incident_ref.in_(references)))) if references else set()

    issues: list[ImportIssue] = []
    valid_rows: list[dict[str, Any]] = []
    sample_rows: list[ImportRowPreview] = []
    seen_refs: set[str] = set()

    def issue(row_number: int, incident_ref: str, message: str) -> None:
        issues.append(ImportIssue(row=row_number, incident_id=incident_ref or None, message=message))

    for row_number, values in source_rows:
        incident_ref = _text(values.get("incident_ref"))
        row_errors: list[str] = []
        normalized: dict[str, Any] = {"incident_ref": incident_ref}
        if not incident_ref:
            row_errors.append("Incident ID is required")
        elif len(incident_ref) > 60:
            row_errors.append("Incident ID cannot exceed 60 characters")
        elif incident_ref in existing or incident_ref in seen_refs:
            row_errors.append("Incident ID already exists in the registry or this workbook")
        seen_refs.add(incident_ref)

        try:
            normalized["date_detected"] = _date(values.get("date_detected"))
        except ValueError as exc:
            row_errors.append(str(exc))

        channel = _text(values.get("channel")) or None
        if channel and len(channel) > 100:
            row_errors.append("Channel cannot exceed 100 characters")
        normalized["channel"] = channel

        category_name = _text(values.get("category"))
        category = categories.get(category_name.casefold())
        if not category:
            row_errors.append("Fraud Category must match an active reference value")
        normalized["category"] = category

        type_name = _text(values.get("fraud_type"))
        subtype = subtype_map.get((category.id, type_name.casefold())) if category and type_name else None
        if type_name and not subtype:
            row_errors.append("Fraud Type must match an active type under the selected Fraud Category")
        normalized["subtype"] = subtype

        severity_text = _text(values.get("severity"))
        severity = SEVERITIES.get(severity_text.casefold()) if severity_text else None
        if severity_text and not severity:
            row_errors.append("Severity must be Low, Medium, High, or Critical")
        normalized["severity"] = severity

        description = _text(values.get("brief_description"))
        if not description or len(description) > 500:
            row_errors.append("Incident Brief Description is required and must not exceed 500 characters")
        normalized["brief_description"] = description

        control_gap = _text(values.get("control_gap")) or None
        normalized["control_gap"] = control_gap

        historical_registrar = _text(values.get("historical_registrar")) or None
        if historical_registrar and len(historical_registrar) > 150:
            row_errors.append("Incident Registered By cannot exceed 150 characters")
        normalized["historical_registrar"] = historical_registrar

        try:
            loss = _decimal(values.get("financial_loss"), "Financial Loss")
            recovered = _decimal(values.get("amount_recovered"), "Amount Recovered")
            net_loss = _decimal(values.get("net_loss"), "Net Loss")
            if recovered > loss:
                row_errors.append("Amount Recovered cannot exceed Financial Loss")
            calculated_net = loss - recovered
            if net_loss != calculated_net:
                row_errors.append("Net Loss does not match Financial Loss minus Amount Recovered")
            normalized.update(financial_loss=loss, amount_recovered=recovered, net_loss=calculated_net)
        except ValueError as exc:
            row_errors.append(str(exc))

        currency = _text(values.get("currency")).upper() or override
        if not currency:
            row_errors.append("Currency is missing; add a Currency column or enter a one-currency override")
        elif not re.fullmatch(r"[A-Z]{3}", currency):
            row_errors.append("Currency must be a three-letter code")
        normalized["currency"] = currency

        status_name = _text(values.get("status"))
        status_row = statuses.get(status_name.casefold())
        if not status_row:
            row_errors.append("Incident Status must match an active reference value")
        normalized["status"] = status_row

        if row_errors:
            for message in row_errors:
                issue(row_number, incident_ref, message)
        else:
            valid_rows.append(normalized)

        if len(sample_rows) < MAX_PREVIEW_ROWS:
            sample_rows.append(ImportRowPreview(
                row=row_number, incident_id=incident_ref or None,
                detection_date=normalized.get("date_detected"),
                fraud_category=category_name or None, fraud_type=type_name or None,
                severity=severity, financial_loss=str(normalized["financial_loss"]) if "financial_loss" in normalized else None,
                amount_recovered=str(normalized["amount_recovered"]) if "amount_recovered" in normalized else None,
                net_loss=str(normalized["net_loss"]) if "net_loss" in normalized else None,
                currency=currency, status=status_name or None,
            ))

    total = len(source_rows)
    invalid = total - len(valid_rows)
    return ImportAnalysis(
        preview=IncidentImportPreview(
            total_rows=total, valid_rows=len(valid_rows), invalid_rows=invalid,
            currency_override=override, ignored_columns=ignored_columns,
            rows=sample_rows, issues=issues[:500],
        ),
        valid_rows=valid_rows,
    )
