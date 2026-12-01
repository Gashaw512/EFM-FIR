import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Severity = Literal["Low", "Medium", "High", "Critical"]
CreateAction = Literal["save", "submit"]


class IncidentCreate(BaseModel):
    registration_request_id: uuid.UUID
    date_detected: date
    channel: str | None = Field(default=None, max_length=100)
    fraud_category_id: uuid.UUID
    fraud_type_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    external_reference: str | None = Field(default=None, max_length=100)
    severity: Severity
    brief_description: str = Field(min_length=1, max_length=500)
    detailed_description: str | None = Field(default=None, max_length=50000)
    control_gap_identified: str | None = Field(default=None, max_length=10000)
    amount_involved: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    financial_loss: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    amount_recovered: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    currency: str = Field(default="ETB", min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    action: CreateAction = "save"

    @field_validator("brief_description", mode="before")
    @classmethod
    def _trim_brief_description(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _recovery_cannot_exceed_loss(self):
        if self.amount_recovered is not None and self.amount_recovered > self.financial_loss:
            raise ValueError("Amount recovered cannot exceed financial loss")
        return self


class IncidentUpdate(BaseModel):
    date_detected: date | None = None
    channel: str | None = Field(default=None, max_length=100)
    fraud_category_id: uuid.UUID | None = None
    fraud_type_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    external_reference: str | None = Field(default=None, max_length=100)
    severity: Severity | None = None
    brief_description: str | None = Field(default=None, min_length=1, max_length=500)
    detailed_description: str | None = Field(default=None, max_length=50000)
    control_gap_identified: str | None = Field(default=None, max_length=10000)
    amount_involved: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    financial_loss: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    amount_recovered: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")

    @field_validator("brief_description", mode="before")
    @classmethod
    def _trim_brief_description(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class IncidentStatusChange(BaseModel):
    status_id: uuid.UUID
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def _trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value


class IncidentConfirmationChange(BaseModel):
    is_confirmed_fraud: bool
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def _trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value


class IncidentListItem(BaseModel):
    id: uuid.UUID
    incident_ref: str
    registered_by_user_id: uuid.UUID
    date_detected: date | None
    channel: str | None
    fraud_category: str | None
    fraud_type: str | None
    severity: str | None
    brief_description: str | None
    financial_loss: str | None
    amount_recovered: str | None
    net_loss: str | None
    currency: str | None
    status: str | None
    registered_by: str
    responsible_branch: str | None = None
    imported_from_excel: bool = False
    import_batch_id: str | None = None
    import_source_row: int | None = None
    import_missing_fields: list[str] = Field(default_factory=list)
    import_outcome: str | None = None
    imported_source_status: str | None = None


class StatusHistoryItem(BaseModel):
    from_status: str | None
    to_status: str
    changed_by: str
    changed_at: datetime
    reason: str | None


class IncidentEntityAssociation(BaseModel):
    entity_id: uuid.UUID
    entity_ref: str
    entity_type: str
    full_name: str | None = None
    full_name_restricted: bool = False
    role: str | None
    association_status: str
    confidence: Decimal | None = None


class IncidentIndicatorAssociation(BaseModel):
    indicator_id: uuid.UUID
    indicator_type: str
    value: str
    role: str | None


class IncidentVictimAssociation(BaseModel):
    victim_id: uuid.UUID
    victim_ref: str
    full_name: str | None
    customer_reference: str | None
    branch: str | None
    claim_status: str | None
    notification_status: str | None


class IncidentVictimAssociationHistoryItem(BaseModel):
    victim_ref: str
    action: Literal["Linked", "Unlinked"]
    changed_by: str | None
    changed_at: datetime


class RelatedHistoricalIncident(BaseModel):
    incident_id: uuid.UUID
    incident_ref: str
    relationship: str


class IncidentDetail(IncidentListItem):
    view_scope: Literal["full", "oversight"]
    historical_excel_registrar: str | None = None
    fraud_category_id: uuid.UUID | None
    fraud_type_id: uuid.UUID | None
    fraud_scenario_id: uuid.UUID | None = None
    fraud_scenario_code: str | None = None
    fraud_scenario_name: str | None = None
    primary_department_id: uuid.UUID | None = None
    supporting_department_ids: list[uuid.UUID] = Field(default_factory=list)
    primary_department_name: str | None = None
    supporting_department_names: list[str] = Field(default_factory=list)
    ownership_needs_review: bool = False
    branch_id: uuid.UUID | None
    incident_date: date | None
    date_reported: date | None
    detailed_description: str | None
    control_gap_identified: str | None
    amount_involved: str | None
    detection_method: str | None
    incident_location: str | None
    external_reference: str | None
    transaction_reference: str | None
    investigation_status: str | None
    is_confirmed_fraud: bool
    assigned_officer: str | None
    created_at: datetime
    updated_at: datetime
    status_history: list[StatusHistoryItem]
    associated_victims: list[IncidentVictimAssociation] = Field(default_factory=list)
    victim_association_history: list[IncidentVictimAssociationHistoryItem] = Field(default_factory=list)
    associated_entities: list[IncidentEntityAssociation] = Field(default_factory=list)
    associated_indicators: list[IncidentIndicatorAssociation] = Field(default_factory=list)
    related_historical_incidents: list[RelatedHistoricalIncident] = Field(default_factory=list)


class IncidentPage(BaseModel):
    items: list[IncidentListItem]
    total: int
    page: int
    page_size: int
