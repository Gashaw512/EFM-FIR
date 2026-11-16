from datetime import date

from pydantic import BaseModel


class ImportIssue(BaseModel):
    row: int
    incident_id: str | None = None
    message: str


class ImportRowPreview(BaseModel):
    row: int
    incident_id: str | None = None
    detection_date: date | None = None
    fraud_category: str | None = None
    fraud_type: str | None = None
    severity: str | None = None
    financial_loss: str | None = None
    amount_recovered: str | None = None
    net_loss: str | None = None
    currency: str | None = None
    status: str | None = None


class IncidentImportPreview(BaseModel):
    total_rows: int
    valid_rows: int
    invalid_rows: int
    currency_override: str | None
    ignored_columns: list[str]
    rows: list[ImportRowPreview]
    issues: list[ImportIssue]


class IncidentImportResult(BaseModel):
    imported_count: int
    incident_ids: list[str]

