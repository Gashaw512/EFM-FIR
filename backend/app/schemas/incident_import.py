from datetime import date

from pydantic import BaseModel, Field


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
    outcome: str
    reasons: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)


class IncidentImportPreview(BaseModel):
    total_rows: int
    complete_rows: int
    incomplete_rows: int
    rejected_rows: int
    valid_rows: int
    invalid_rows: int
    currency_override: str | None
    ignored_columns: list[str]
    rows: list[ImportRowPreview]
    issues: list[ImportIssue]


class IncidentImportResult(BaseModel):
    imported_count: int
    complete_count: int
    incomplete_count: int
    rejected_count: int
    incident_ids: list[str]
    rows: list[ImportRowPreview]

