"""Preview and import historical incident rows from the approved Excel register shape."""
from __future__ import annotations

import csv
from difflib import SequenceMatcher
import hashlib
import io
import json
import math
import re
import uuid
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import PurePath
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Branch, FraudSubtype, FraudType, Incident, IncidentStatus
from app.schemas.incident_import import ImportColumn, ImportField, ImportIssue, ImportRowPreview, IncidentImportPreview

MAX_IMPORT_ROWS = 5000
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PREVIEW_ROWS = 25
MAX_IMPORT_COLUMNS = 100
MAX_HEADER_LENGTH = 200
SEVERITIES = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}
CENT = Decimal("0.01")
_EXCEL_FIELDS = {
    "incident_ref", "date_detected", "channel", "category", "fraud_type", "severity",
    "brief_description", "financial_loss", "amount_recovered", "net_loss", "control_gap",
    "status", "historical_registrar",
}
_SUBMISSION_FIELDS = {
    "date_detected", "category", "fraud_type", "severity", "brief_description", "financial_loss",
    "amount_recovered", "currency", "status", "branch", "control_gap",
}
_ROW_CORRECTION_FIELDS = {
    "incident_ref", "date_detected", "channel", "category", "fraud_type", "severity",
    "brief_description", "financial_loss", "amount_recovered", "net_loss", "control_gap",
    "status", "historical_registrar", "currency", "branch", "external_reference",
}
_CORRECTABLE_REFERENCE_FIELDS = {"category", "fraud_type", "status", "branch"}

_HEADER_NAMES = {
    "incidentid": "incident_ref",
    "incidentreference": "incident_ref",
    "incidentregistryid": "incident_ref",
    "registryid": "incident_ref",
    "detectiondate": "date_detected",
    "datedetected": "date_detected",
    "dateofdetection": "date_detected",
    "channel": "channel",
    "reportingchannel": "channel",
    "detectionchannel": "channel",
    "fraudcategory": "category",
    "category": "category",
    "fraudtype": "fraud_type",
    "fraudsubtype": "fraud_type",
    "severity": "severity",
    "incidentbriefdescription": "brief_description",
    "briefdescription": "brief_description",
    "description": "brief_description",
    "summary": "brief_description",
    "incidentdescription": "brief_description",
    "incidentdetails": "brief_description",
    "financeloss": "financial_loss",
    "financialloss": "financial_loss",
    "amountlost": "financial_loss",
    "lossamount": "financial_loss",
    "amountrecovered": "amount_recovered",
    "recoveredamount": "amount_recovered",
    "recoveryamount": "amount_recovered",
    "netloss": "net_loss",
    "controlgapidentified": "control_gap",
    "controlgap": "control_gap",
    "incidentstatus": "status",
    "status": "status",
    "incidentregisteredby": "historical_registrar",
    "registeredby": "historical_registrar",
    "registeredofficer": "historical_registrar",
    "officername": "historical_registrar",
    "registrar": "historical_registrar",
    "currency": "currency",
    "currencycode": "currency",
    "responsiblebranch": "branch",
    "branchcode": "branch",
    "responsiblebranchcode": "branch",
    "branchid": "branch",
    "branchnumber": "branch",
    "branchname": "branch",
    "branch": "branch",
    "efmalidclari5": "external_reference",
    "efmalertidclari5": "external_reference",
    "efmalertid": "external_reference",
    "efmalertidentifier": "external_reference",
    "clari5alertid": "external_reference",
}

_FIELD_LABELS = {
    "incident_ref": "Incident Registry ID", "date_detected": "Detection Date", "channel": "Reporting Channel",
    "category": "Fraud Category", "fraud_type": "Fraud Type", "severity": "Severity",
    "brief_description": "Incident Brief Description", "financial_loss": "Financial Loss",
    "amount_recovered": "Amount Recovered", "net_loss": "Net Loss", "control_gap": "Control Gap Identified",
    "status": "Incident Status", "historical_registrar": "Incident Registered By", "currency": "Currency",
    "branch": "Responsible Branch", "external_reference": "EFM Alert ID (Clari5)",
}
_FIELD_DESCRIPTIONS = {
    "incident_ref": "Existing incident reference from the source register. Leave unmapped if the source has no ID; EFM-FIR can allocate one only from an approved type code.",
    "date_detected": "Date the incident was detected. A blank date remains unknown.",
    "channel": "How the incident was reported or detected, using the source wording.",
    "category": "Fraud scenario. Match an active EFM-FIR Fraud Category.",
    "fraud_type": "Optional Fraud Type such as Internal or External. Independent types may be used across categories.",
    "severity": "Severity using the approved Low, Medium, High, or Critical values.",
    "brief_description": "Short incident summary. Missing text stays blank for authorized completion.",
    "financial_loss": "Recorded financial loss. Do not map unrelated amount columns here.",
    "amount_recovered": "Amount recovered. Recovery cannot exceed recorded loss without an approved adjustment.",
    "net_loss": "Checked against loss minus recovery; EFM-FIR calculates net loss from those amounts.",
    "control_gap": "Control gap information recorded in the source register.",
    "status": "Source incident status. Incomplete rows do not receive an EFM-FIR workflow status automatically.",
    "historical_registrar": "Name recorded as the historical registrar in the source workbook; your signed-in account is separately recorded as importer.",
    "currency": "Three-letter currency code for the financial values in that row. No currencies are combined.",
    "branch": "Responsible branch, if identified in the source. A blank remains unspecified.",
    "external_reference": "Optional Clari5 EFM Alert ID copied from the source; EFM-FIR does not generate it.",
}


class ImportFileError(ValueError):
    pass


@dataclass
class ImportAnalysis:
    preview: IncidentImportPreview
    importable_rows: list[dict[str, Any]]
    row_results: list[ImportRowPreview]
    content_hash: str
    source_column_mapping: list[dict[str, Any]]


@dataclass(frozen=True)
class FinancialAmounts:
    """Normalized source amounts; absent or invalid cells remain None, never zero."""

    financial_loss: Decimal | None
    amount_recovered: Decimal | None
    source_net_loss: Decimal | None
    currency_code: str | None = None
    errors: tuple[str, ...] = ()


def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())


def _reference_index(items: list[Any]) -> tuple[dict[str, Any], dict[str, list[Any]]]:
    """Index approved reference names for exact and punctuation-insensitive matching."""
    exact: dict[str, Any] = {}
    normalized: dict[str, list[Any]] = {}
    for item in items:
        exact[item.name.casefold()] = item
        normalized.setdefault(_key(item.name), []).append(item)
    return exact, normalized


def _resolve_reference(value: str, index: tuple[dict[str, Any], dict[str, list[Any]]]) -> tuple[Any | None, bool]:
    """Return a unique approved reference and whether normalized matching was ambiguous."""
    if not value:
        return None, False
    exact, normalized = index
    match = exact.get(value.casefold())
    if match is not None:
        return match, False
    candidates = normalized.get(_key(value), [])
    if len(candidates) == 1:
        return candidates[0], False
    return None, len(candidates) > 1


def _suggest_reference(value: str, items: list[Any]) -> dict[str, str] | None:
    """Return a review-only suggestion; suggestions never resolve a reference."""
    if not value:
        return None
    source = _key(value)
    candidates = [(SequenceMatcher(None, source, _key(item.name)).ratio(), item) for item in items]
    if not candidates:
        return None
    score, item = max(candidates, key=lambda candidate: candidate[0])
    if score < 0.58:
        return None
    return {"id": str(item.id), "name": item.name, "confidence": f"{score:.0%}; confirm"}


def _matrix(
    filename: str,
    content: bytes,
    column_mapping: dict[int, str | None] | None = None,
) -> list[list[Any]]:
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
                                column = (column_mapping or {}).get(index)
                                if not column and index < len(header):
                                    column = _HEADER_NAMES.get(_key(header[index].value))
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


def _decimal_and_currency(value: Any, label: str) -> tuple[Decimal, str | None]:
    if value is None or str(value).strip() == "":
        raise ValueError(f"{label} is required")
    raw = str(value).strip()
    currency_tokens: list[str] = []
    prefix = re.match(r"^([A-Za-z]{3})\s+(.+)$", raw)
    if prefix:
        currency_tokens.append(prefix.group(1).upper())
        raw = prefix.group(2).strip()
    suffix = re.match(r"^(.+?)\s+([A-Za-z]{3})$", raw)
    if suffix:
        currency_tokens.append(suffix.group(2).upper())
        raw = suffix.group(1).strip()
    if len(set(currency_tokens)) > 1:
        raise ValueError(f"{label} contains conflicting currency codes")
    if "," in raw:
        # Accept conventional thousands grouping only; do not silently turn a
        # malformed value such as "1,2" into the plausible but incorrect 12.
        if not re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?", raw):
            raise ValueError(f"{label} must be a valid number; use commas only as thousands separators and a dot for decimals")
        raw = raw.replace(",", "")
    try:
        amount = Decimal(raw)
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a valid number") from None
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{label} must be zero or greater")
    try:
        rounded_amount = amount.quantize(CENT)
        valid_precision = rounded_amount == amount
        if not valid_precision and isinstance(value, float) and math.isfinite(value):
            # XLSX numeric cells are IEEE-754 floats. Accept only the tiny
            # representational residue around a cent value, never meaningful
            # extra decimal places supplied by the workbook.
            ulp_tolerance = min(Decimal(str(math.ulp(value))) * 2, Decimal("0.00000001"))
            valid_precision = abs(amount - rounded_amount) <= ulp_tolerance
            if valid_precision:
                amount = rounded_amount
        valid_precision = valid_precision and amount <= Decimal("9999999999999999.99")
    except InvalidOperation:
        valid_precision = False
    if not valid_precision:
        raise ValueError(f"{label} must have at most 16 whole digits and 2 decimal places")
    return amount, currency_tokens[0] if currency_tokens else None


def _parse_financial_amounts(
    values: dict[str, Any],
    source_headers: dict[str, str],
) -> FinancialAmounts:
    """Parse all financial destinations through one stable result contract."""
    parsed: dict[str, Decimal | None] = {
        "financial_loss": None,
        "amount_recovered": None,
        "net_loss": None,
    }
    errors: list[str] = []
    currency_codes: set[str] = set()
    fields = (
        ("financial_loss", "Financial Loss"),
        ("amount_recovered", "Amount Recovered"),
        ("net_loss", "Net Loss"),
    )
    for key, label in fields:
        raw = values.get(key)
        if raw is None or str(raw).strip() == "":
            continue
        header = source_headers.get(key)
        source_label = f"{label} (source column '{header}')" if header else label
        try:
            amount, currency_code = _decimal_and_currency(raw, source_label)
            parsed[key] = amount
            if currency_code:
                currency_codes.add(currency_code)
        except ValueError as exc:
            errors.append(str(exc))

    if len(currency_codes) > 1:
        errors.append("Financial amount cells contain different currency codes")

    resolved_currency = next(iter(currency_codes)) if len(currency_codes) == 1 else None
    return FinancialAmounts(
        financial_loss=parsed["financial_loss"],
        amount_recovered=parsed["amount_recovered"],
        source_net_loss=parsed["net_loss"],
        currency_code=resolved_currency,
        errors=tuple(errors),
    )


def _date(value: Any, date_format: str | None = None) -> date | None:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value < 1 or value > 2958465:
            raise ValueError(f"Detection Date '{value}' is outside the supported Excel date range")
        try:
            parsed = from_excel(value)
            parsed_date = parsed.date() if isinstance(parsed, datetime) else parsed
            if isinstance(parsed_date, date):
                return parsed_date
            raise ValueError
        except (OverflowError, TypeError, ValueError):
            raise ValueError(f"Detection Date '{value}' is not a valid Excel serial date") from None
    raw = str(value).strip()
    try:
        if len(raw) == 10:
            return date.fromisoformat(raw)
        return datetime.fromisoformat(raw).date()
    except (TypeError, ValueError):
        pass
    year_first = re.fullmatch(r"(\d{4})[/.](\d{1,2})[/.](\d{1,2})", raw)
    if year_first:
        try:
            return date(*map(int, year_first.groups()))
        except ValueError:
            raise ValueError(f"Detection Date '{raw}' is not a valid calendar date") from None
    for date_pattern in ("%d-%b-%Y", "%d %b %Y", "%b %d, %Y", "%d %B %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(raw, date_pattern).date()
        except ValueError:
            continue
    # Parse unambiguous day/month values automatically; never guess when both
    # components could be a month. The administrator can confirm DMY or MDY.
    match = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", raw)
    if match:
        first, second, year = map(int, match.groups())
        selected = date_format.upper() if date_format else None
        if selected not in (None, "DMY", "MDY"):
            raise ValueError("Choose DMY or MDY for the date format")
        if selected is None:
            if first <= 12 and second <= 12:
                raise ValueError(f"Detection Date '{raw}' is ambiguous; confirm day/month/year or month/day/year")
            selected = "DMY" if first > 12 else "MDY"
        day, month = (first, second) if selected == "DMY" else (second, first)
        try:
            return date(year, month, day)
        except ValueError:
            raise ValueError(f"Detection Date '{raw}' is not a valid calendar date") from None
    raise ValueError(f"Detection Date '{raw}' could not be interpreted; use YYYY-MM-DD or confirm a supported date format") from None


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def analyze_import(
    db: Session,
    filename: str,
    content: bytes,
    currency_override: str | None = None,
    column_mapping: dict[int, str | None] | None = None,
    date_format: str | None = None,
    reference_mappings: dict[str, dict[str, str]] | None = None,
    row_corrections: dict[int, dict[str, str | None]] | None = None,
) -> ImportAnalysis:
    if not content:
        raise ImportFileError("The uploaded file is empty.")
    if len(content) > MAX_FILE_BYTES:
        raise ImportFileError("The file is larger than the 10 MB import limit.")
    matrix = _matrix(filename, content, column_mapping)
    if not matrix:
        raise ImportFileError("The uploaded file has no header row.")

    headers = matrix[0]
    if len(headers) > MAX_IMPORT_COLUMNS:
        raise ImportFileError(f"The workbook has more than {MAX_IMPORT_COLUMNS} columns; remove unrelated columns or split the workbook.")
    suggested_by_index: dict[int, str] = {}
    raw_columns: list[dict[str, Any]] = []
    for index, header in enumerate(headers):
        header_text = _text(header) or f"(Blank column {index + 1})"
        if len(header_text) > MAX_HEADER_LENGTH:
            raise ImportFileError(f"Column heading {index + 1} exceeds {MAX_HEADER_LENGTH} characters.")
        suggested = _HEADER_NAMES.get(_key(header))
        if suggested:
            suggested_by_index[index] = suggested
        raw_columns.append({"source_index": index, "header": header_text, "suggested_field": suggested})

    if column_mapping is not None:
        for source_index, field in column_mapping.items():
            if source_index < 0 or source_index >= len(headers):
                raise ImportFileError("The mapping refers to a column that is not in the uploaded workbook.")
            if field not in (None, "", *_FIELD_LABELS.keys()):
                raise ImportFileError("The mapping contains an unsupported EFM-FIR field.")

    suggested_counts: dict[str, int] = {}
    for suggested in suggested_by_index.values():
        suggested_counts[suggested] = suggested_counts.get(suggested, 0) + 1
    indexes: dict[str, int] = {}
    ignored_columns: list[str] = []
    columns: list[ImportColumn] = []
    audit_mapping: list[dict[str, Any]] = []
    for column in raw_columns:
        source_index = column["source_index"]
        suggested = column["suggested_field"]
        unique_suggestion = bool(suggested and suggested_counts[suggested] == 1)
        if column_mapping is None:
            selected = suggested if unique_suggestion else None
        else:
            selected = column_mapping.get(source_index, suggested if unique_suggestion else None) or None
        if selected:
            if selected in indexes:
                raise ImportFileError(f"Map only one source column to {_FIELD_LABELS[selected]}; clear or ignore the other column.")
            indexes[selected] = source_index
            audit_mapping.append({"source_index": source_index, "source_header": column["header"], "incident_field": selected})
        elif any(_text(row[source_index]) for row in matrix[1:] if source_index < len(row)):
            ignored_columns.append(column["header"])
        populated = sum(1 for row in matrix[1:] if source_index < len(row) and _text(row[source_index]))
        confidence = "manual" if selected and selected != suggested else "high" if selected else "ambiguous" if suggested else "none"
        columns.append(ImportColumn(
            source_index=source_index, header=column["header"], suggested_field=suggested,
            mapped_field=selected, confidence=confidence, populated_rows=populated,
        ))

    source_rows = []
    for row_number, cells in enumerate(matrix[1:], start=2):
        if not any(_text(value) for value in cells):
            continue
        if len(source_rows) >= MAX_IMPORT_ROWS:
            raise ImportFileError(f"The workbook exceeds the {MAX_IMPORT_ROWS:,} row limit.")
        source_rows.append((row_number, {field: cells[index] if index < len(cells) else None for field, index in indexes.items()}))
    if not source_rows:
        raise ImportFileError("No incident rows were found below the header.")

    row_corrections = row_corrections or {}
    source_row_numbers = {row_number for row_number, _ in source_rows}
    normalized_corrections: dict[int, dict[str, str | None]] = {}
    if len(row_corrections) > MAX_IMPORT_ROWS:
        raise ImportFileError("Too many row corrections were supplied.")
    for row_number, corrections in row_corrections.items():
        if isinstance(row_number, bool) or not isinstance(row_number, int) or row_number not in source_row_numbers:
            raise ImportFileError("A correction refers to a row that is not in this workbook.")
        if not isinstance(corrections, dict) or len(corrections) > len(_ROW_CORRECTION_FIELDS):
            raise ImportFileError("Each row correction must be a bounded object of supported incident fields.")
        current: dict[str, str | None] = {}
        for field, value in corrections.items():
            if field not in _ROW_CORRECTION_FIELDS or (value is not None and not isinstance(value, str)):
                raise ImportFileError("A row correction contains an unsupported field or value.")
            if value is not None and len(value) > 1000:
                raise ImportFileError("A corrected value exceeds the 1,000 character limit.")
            current[field] = value
        normalized_corrections[row_number] = current

    override = (currency_override or "").strip().upper() or None
    if override and not re.fullmatch(r"[A-Z]{3}", override):
        raise ImportFileError("Currency override must be a three-letter currency code.")

    if date_format and date_format.upper() not in ("DMY", "MDY"):
        raise ImportFileError("Date format must be DMY or MDY.")
    reference_mappings = reference_mappings or {}
    if set(reference_mappings) - {"category", "fraud_type", "branch", "status"}:
        raise ImportFileError("The reference mapping contains an unsupported field.")

    category_rows = list(db.scalars(select(FraudType).where(FraudType.is_active.is_(True))))
    categories = _reference_index(category_rows)
    subtypes = list(db.scalars(select(FraudSubtype).where(FraudSubtype.is_active.is_(True))))
    subtype_indexes = {
        category.id: _reference_index([item for item in subtypes if item.fraud_type_id is None or item.fraud_type_id == category.id])
        for category in category_rows
    }
    status_rows = list(db.scalars(select(IncidentStatus).where(IncidentStatus.is_active.is_(True))))
    branch_rows = list(db.scalars(select(Branch).where(Branch.is_active.is_(True))))
    statuses = _reference_index(status_rows)
    branches = _reference_index(branch_rows)
    branch_codes = _reference_index([type("BranchCode", (), {"name": row.code})() for row in branch_rows if row.code])
    branch_code_by_name = {_key(row.code): row for row in branch_rows if row.code}
    reference_objects = {
        "category": {str(row.id): row for row in category_rows},
        "fraud_type": {str(row.id): row for row in subtypes},
        "branch": {str(row.id): row for row in branch_rows},
        "status": {str(row.id): row for row in status_rows},
    }
    for corrections in normalized_corrections.values():
        for field in _CORRECTABLE_REFERENCE_FIELDS:
            value = corrections.get(field)
            if value and value not in reference_objects[field]:
                raise ImportFileError(f"A corrected {field.replace('_', ' ')} must select an active EFM-FIR reference.")
    for field, mappings in reference_mappings.items():
        if not isinstance(mappings, dict) or len(mappings) > 500:
            raise ImportFileError("Reference mappings must be a bounded object of source values and approved reference IDs.")
        for source_value, target_id in mappings.items():
            if not isinstance(source_value, str) or not _text(source_value) or len(source_value) > 200 or not isinstance(target_id, str) or target_id not in reference_objects[field]:
                raise ImportFileError(f"A {field.replace('_', ' ')} mapping is invalid or points to an inactive reference.")
    references = [
        _text({**values, **{field: value or "" for field, value in normalized_corrections.get(row_number, {}).items()}}.get("incident_ref"))
        for row_number, values in source_rows
    ]
    references = [reference for reference in references if reference]
    existing = set(db.scalars(select(Incident.incident_ref).where(Incident.incident_ref.in_(references)))) if references else set()

    issues: list[ImportIssue] = []
    importable_rows: list[dict[str, Any]] = []
    sample_rows: list[ImportRowPreview] = []
    row_results: list[ImportRowPreview] = []
    seen_refs: set[str] = set()
    digest = hashlib.sha256(content).hexdigest()

    def issue(row_number: int, incident_ref: str, message: str) -> None:
        issues.append(ImportIssue(row=row_number, incident_id=incident_ref or None, message=message))

    for row_number, original_values in source_rows:
        row_correction = normalized_corrections.get(row_number, {})
        values = {**original_values, **{field: value or "" for field, value in row_correction.items()}}
        incident_ref = _text(values.get("incident_ref"))
        source_incident_ref = _text(original_values.get("incident_ref")) or None
        row_errors: list[str] = []
        warnings: list[str] = []
        normalized: dict[str, Any] = {"incident_ref": incident_ref or None, "source_incident_ref": source_incident_ref,
                                       "source_row": row_number}
        if incident_ref and len(incident_ref) > 60:
            row_errors.append("Incident ID cannot exceed 60 characters")
        elif incident_ref and (incident_ref in existing or incident_ref in seen_refs):
            warnings.append("Source Incident ID is already in use; EFM-FIR will assign a new ID. The source value is retained in import history.")
            incident_ref = ""
            normalized["incident_ref"] = None
        if incident_ref:
            seen_refs.add(incident_ref)

        normalized["date_detected"] = None
        try:
            normalized["date_detected"] = _date(values.get("date_detected"), date_format)
        except ValueError as exc:
            # A date that cannot safely be interpreted remains unset for
            # completion. Its original cell is retained in import provenance.
            warnings.append(str(exc))

        channel = _text(values.get("channel")) or None
        if channel and len(channel) > 100:
            row_errors.append("Channel cannot exceed 100 characters")
        normalized["channel"] = channel

        category_name = _text(values.get("category"))
        category_mapping = next((target for source, target in reference_mappings.get("category", {}).items()
                                 if _key(source) == _key(category_name)), None)
        category = (reference_objects["category"].get(row_correction.get("category"))
                    if "category" in row_correction and row_correction.get("category")
                    else reference_objects["category"].get(category_mapping) if category_mapping else None)
        category_ambiguous = False
        if category is None and "category" not in row_correction:
            category, category_ambiguous = _resolve_reference(category_name, categories)
        if category is not None and "category" in row_correction:
            category_name = category.name
        if category_name and not category:
            pass  # Unresolved legacy wording remains visible and can be completed later.
        normalized["category"] = category

        type_name = _text(values.get("fraud_type"))
        subtype_mapping = next((target for source, target in reference_mappings.get("fraud_type", {}).items()
                                if _key(source) == _key(type_name)), None)
        subtype = (reference_objects["fraud_type"].get(row_correction.get("fraud_type"))
                   if "fraud_type" in row_correction and row_correction.get("fraud_type")
                   else reference_objects["fraud_type"].get(subtype_mapping) if subtype_mapping else None)
        subtype_ambiguous = False
        if subtype is None and category and "fraud_type" not in row_correction:
            subtype, subtype_ambiguous = _resolve_reference(type_name, subtype_indexes.get(category.id, ({}, {})))
        if subtype is not None and subtype.fraud_type_id is not None and (category is None or subtype.fraud_type_id != category.id):
            row_errors.append("The selected Fraud Type belongs to a different Fraud Category")
            subtype = None
        if subtype is not None and "fraud_type" in row_correction:
            type_name = subtype.name
        normalized["subtype"] = subtype

        severity_text = _text(values.get("severity"))
        severity = SEVERITIES.get(severity_text.casefold()) if severity_text else None
        if severity_text and not severity:
            warnings.append("Source severity is not an approved EFM-FIR value; select a valid severity or leave it incomplete.")
        normalized["severity"] = severity

        description = _text(values.get("brief_description"))
        if len(description) > 500:
            row_errors.append("Incident Brief Description cannot exceed 500 characters")
        normalized["brief_description"] = description or None

        control_gap = _text(values.get("control_gap")) or None
        normalized["control_gap"] = control_gap

        historical_registrar = _text(values.get("historical_registrar")) or None
        if historical_registrar and len(historical_registrar) > 150:
            row_errors.append("Incident Registered By cannot exceed 150 characters")
        normalized["historical_registrar"] = historical_registrar

        source_headers = {field: _text(headers[index]) for field, index in indexes.items()}
        amounts = _parse_financial_amounts(values, source_headers)
        row_errors.extend(amounts.errors)
        loss, recovered, source_net = amounts.financial_loss, amounts.amount_recovered, amounts.source_net_loss
        calculated_net = loss - recovered if loss is not None and recovered is not None else None
        if loss is not None and recovered is not None and recovered > loss:
            row_errors.append("Amount Recovered cannot exceed Financial Loss")
        net_difference = None
        if source_net is not None and calculated_net is None:
            warnings.append("Source Net Loss is retained for review; EFM-FIR could not calculate net loss without both loss and recovery values")
        elif source_net is not None and calculated_net is not None and source_net != calculated_net:
            net_difference = source_net - calculated_net
            warnings.append("Source Net Loss differs from the calculated loss minus recovery; the calculated value is authoritative")
        normalized.update(financial_loss=loss, amount_recovered=recovered, net_loss=calculated_net)
        normalized.update(source_net_loss=source_net, net_loss_difference=net_difference)
        normalized["source_reference_values"] = {
            "incident_id": source_incident_ref,
            "category": _text(original_values.get("category")) or None,
            "fraud_type": _text(original_values.get("fraud_type")) or None,
            "branch": _text(original_values.get("branch")) or None,
            "status": _text(original_values.get("status")) or None,
        }
        normalized["source_detection_date"] = _text(original_values.get("date_detected")) or None
        normalized["source_currency"] = _text(original_values.get("currency")).upper() or None
        normalized["applied_corrections"] = {
            field: {"source": _text(original_values.get(field)) or None, "corrected": value or None}
            for field, value in row_correction.items()
            if _text(original_values.get(field)) != _text(value)
        }

        if "currency" in row_correction:
            # An explicit row correction takes precedence over the file-wide
            # default, including when the administrator deliberately clears it.
            currency = _text(row_correction.get("currency")).upper() or None
        else:
            currency = _text(values.get("currency")).upper() or override
        if amounts.currency_code:
            if currency and currency != amounts.currency_code:
                row_errors.append("Currency code in financial amount cells does not match the Currency column or import override")
            elif not currency:
                currency = amounts.currency_code
        if currency and not re.fullmatch(r"[A-Z]{3}", currency):
            row_errors.append("Currency must be a three-letter code")
        normalized["currency"] = currency

        branch_name = _text(values.get("branch"))
        branch_mapping = next((target for source, target in reference_mappings.get("branch", {}).items()
                               if _key(source) == _key(branch_name)), None)
        branch = (reference_objects["branch"].get(row_correction.get("branch"))
                  if "branch" in row_correction and row_correction.get("branch")
                  else reference_objects["branch"].get(branch_mapping) if branch_mapping else None)
        branch_ambiguous = False
        if branch is None and "branch" not in row_correction:
            branch, branch_ambiguous = _resolve_reference(branch_name, branches)
        if branch is None and branch_name and "branch" not in row_correction:
            code_match, code_ambiguous = _resolve_reference(branch_name, branch_codes)
            branch = branch_code_by_name.get(_key(code_match.name)) if code_match else None
            branch_ambiguous = branch_ambiguous or code_ambiguous
        if branch is not None and "branch" in row_correction:
            branch_name = branch.name
        normalized["branch"] = branch

        external_reference = _text(values.get("external_reference")) or None
        if external_reference and len(external_reference) > 100:
            row_errors.append("EFM Alert ID (Clari5) cannot exceed 100 characters")
        normalized["external_reference"] = external_reference

        status_name = _text(values.get("status"))
        status_mapping = next((target for source, target in reference_mappings.get("status", {}).items()
                               if _key(source) == _key(status_name)), None)
        status_row = (reference_objects["status"].get(row_correction.get("status"))
                      if "status" in row_correction and row_correction.get("status")
                      else reference_objects["status"].get(status_mapping) if status_mapping else None)
        if status_row is not None and "status" in row_correction:
            status_name = status_row.name
        # Status mapping is always explicit: an imported label must not create
        # a workflow transition or imply a review/approval that never occurred.
        normalized["status"] = status_row

        suggested_references: dict[str, dict[str, str]] = {}
        if category_name and category is None:
            suggestion = _suggest_reference(category_name, category_rows)
            if suggestion:
                suggested_references["category"] = suggestion
        if type_name and subtype is None:
            eligible_categories = [item for item in subtypes if item.fraud_type_id is None or (category is not None and item.fraud_type_id == category.id)]
            suggestion = _suggest_reference(type_name, eligible_categories)
            if suggestion:
                suggested_references["fraud_type"] = suggestion
        if branch_name and branch is None:
            suggestion = _suggest_reference(branch_name, branch_rows)
            if suggestion:
                suggested_references["branch"] = suggestion

        if not incident_ref and not (category and category.is_active and category.code):
            row_errors.append("Incident ID is blank and no active Fraud Category with an approved ID code is available")

        source_fields_present = set(indexes)
        tracked_source_fields = _EXCEL_FIELDS | (source_fields_present & {"branch", "external_reference", "currency"})
        if "currency" in source_fields_present or amounts.currency_code or loss is not None or recovered is not None:
            tracked_source_fields.add("currency")
        missing_fields = [field for field in tracked_source_fields
                          if not (field == "currency" and (currency or amounts.currency_code))
                          and (values.get(field) is None or str(values.get(field)).strip() == "")]
        unresolved_checks = {
            "date_detected": normalized.get("date_detected"), "category": category,
            "fraud_type": subtype, "severity": severity, "brief_description": description or None,
            "financial_loss": loss, "amount_recovered": recovered, "currency": currency,
            "status": status_row, "branch": branch, "control_gap": control_gap,
        }
        for field, result in unresolved_checks.items():
            if result is None and (values.get(field) is not None or field in tracked_source_fields or field in _SUBMISSION_FIELDS):
                missing_fields.append(field)
        unresolved_fields = [field for field in _SUBMISSION_FIELDS
                             if unresolved_checks.get(field) is None]
        normalized["missing_fields"] = sorted(set(missing_fields))
        normalized["unresolved_fields"] = sorted(unresolved_fields)
        normalized["source_fields"] = sorted(source_fields_present | ({"currency"} if amounts.currency_code else set()))
        normalized["content_hash"] = digest
        normalized["row_key"] = uuid.uuid5(uuid.NAMESPACE_URL, f"efm-fir-import:{digest}:{row_number}")
        prior_import = db.scalar(select(Incident).where(Incident.registration_request_id == normalized["row_key"]))
        if prior_import:
            row_errors.append(f"This exact source row was already imported as {prior_import.incident_ref}")

        outcome = "rejected" if row_errors else "incomplete" if normalized["unresolved_fields"] else "complete"
        normalized["outcome"] = outcome
        if row_errors:
            for message in row_errors:
                issue(row_number, incident_ref, message)
        else:
            importable_rows.append(normalized)

        result_row = ImportRowPreview(
                row=row_number, incident_id=incident_ref or (prior_import.incident_ref if prior_import else None),
                detection_date=normalized.get("date_detected"),
                fraud_category=category_name or None, fraud_type=type_name or None,
                severity=severity,
                financial_loss=format(normalized["financial_loss"], ".2f") if normalized.get("financial_loss") is not None else None,
                amount_recovered=format(normalized["amount_recovered"], ".2f") if normalized.get("amount_recovered") is not None else None,
                net_loss=format(normalized["net_loss"], ".2f") if normalized.get("net_loss") is not None else None,
                currency=currency, status=status_name or None, outcome=outcome, reasons=row_errors,
                missing_fields=normalized["missing_fields"],
                warnings=warnings, classification="blocked" if row_errors else "needs_review" if normalized["unresolved_fields"] or warnings else "ready",
                unresolved_references=[field for field, present, resolved in (
                    ("category", bool(category_name), category), ("fraud_type", bool(type_name), subtype),
                    ("branch", bool(branch_name), branch), ("status", bool(status_name), status_row),
                ) if present and resolved is None],
                suggested_references=suggested_references,
                applied_corrections=normalized["applied_corrections"],
                source_net_loss=format(source_net, ".2f") if source_net is not None else None,
                net_loss_difference=format(net_difference, ".2f") if net_difference is not None else None,
                source_values={field: _text(original_values.get(field)) or None for field in indexes},
            )
        row_results.append(result_row)
        if len(sample_rows) < MAX_PREVIEW_ROWS:
            sample_rows.append(result_row)

    total = len(source_rows)
    rejected = total - len(importable_rows)
    incomplete = sum(1 for row in importable_rows if row["unresolved_fields"])
    complete = len(importable_rows) - incomplete
    ready_rows = sum(1 for row in row_results if row.classification == "ready")
    needs_review_rows = sum(1 for row in row_results if row.classification == "needs_review")
    warning_rows = sum(1 for row in row_results if row.warnings)
    reference_snapshot = [{
        "source_row": row["source_row"],
        "category_id": str(row["category"].id) if row["category"] else None,
        "category_code": row["category"].code if row["category"] else None,
        "subtype_id": str(row["subtype"].id) if row["subtype"] else None,
        "status_id": str(row["status"].id) if row["status"] else None,
        "branch_id": str(row["branch"].id) if row["branch"] else None,
        "outcome": row["outcome"],
    } for row in importable_rows]
    fingerprint_payload = {
        "content_hash": digest, "currency_override": override,
        "column_mapping": audit_mapping, "reference_snapshot": reference_snapshot,
        "date_format": date_format.upper() if date_format else None,
        "reference_mappings": reference_mappings,
        "row_corrections": normalized_corrections,
        "row_results": [row.model_dump(mode="json") for row in row_results],
    }
    preview_fingerprint = hashlib.sha256(json.dumps(fingerprint_payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return ImportAnalysis(
        preview=IncidentImportPreview(
            total_rows=total, complete_rows=complete, incomplete_rows=incomplete, rejected_rows=rejected,
            ready_rows=ready_rows, needs_review_rows=needs_review_rows, warning_rows=warning_rows,
            valid_rows=len(importable_rows), invalid_rows=rejected,
            currency_override=override, preview_fingerprint=preview_fingerprint, ignored_columns=ignored_columns, columns=columns,
            available_fields=[ImportField(name=name, label=label, description=_FIELD_DESCRIPTIONS[name]) for name, label in _FIELD_LABELS.items()],
            rows=sample_rows,
            result_rows=row_results,
            issues=issues[:500],
        ),
        importable_rows=importable_rows,
        row_results=row_results,
        content_hash=digest,
        source_column_mapping=audit_mapping,
    )
