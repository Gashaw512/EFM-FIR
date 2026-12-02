from datetime import date

from pydantic import BaseModel, Field


class ImportIssue(BaseModel):
    row: int
    incident_id: str | None = None
    message: str


class ImportColumn(BaseModel):
    source_index: int
    header: str
    suggested_field: str | None = None
    mapped_field: str | None = None
    confidence: str
    populated_rows: int


class ImportField(BaseModel):
    name: str
    label: str
    description: str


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
    classification: str = "ready"
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    unresolved_references: list[str] = Field(default_factory=list)
    suggested_references: dict[str, dict[str, str]] = Field(default_factory=dict)
    applied_corrections: dict[str, dict[str, str | None]] = Field(default_factory=dict)
    source_net_loss: str | None = None
    net_loss_difference: str | None = None
    source_values: dict[str, str | None] = Field(default_factory=dict)


class IncidentImportPreview(BaseModel):
    total_rows: int
    complete_rows: int
    incomplete_rows: int
    rejected_rows: int
    ready_rows: int = 0
    needs_review_rows: int = 0
    warning_rows: int = 0
    valid_rows: int
    invalid_rows: int
    currency_override: str | None
    preview_fingerprint: str
    ignored_columns: list[str]
    columns: list[ImportColumn] = Field(default_factory=list)
    available_fields: list[ImportField] = Field(default_factory=list)
    rows: list[ImportRowPreview]
    result_rows: list[ImportRowPreview] = Field(default_factory=list)
    issues: list[ImportIssue]


class IncidentImportResult(BaseModel):
    imported_count: int
    complete_count: int
    incomplete_count: int
    rejected_count: int
    incident_ids: list[str]
    rows: list[ImportRowPreview]

