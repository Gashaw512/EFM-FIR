import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EntityType = Literal["Individual", "Organization", "Unknown"]
AssociationStatus = Literal["Suspected", "Confirmed", "Reported", "Unknown", "Cleared"]
IndicatorType = Literal[
    "Bank Account", "Beneficiary Account", "Telephone Number", "Email Address", "Device Identifier",
    "IP Address", "Digital Wallet", "Card Reference", "Transaction Reference", "Merchant Identifier", "Other",
]


class IntelligenceOperationEvidence(BaseModel):
    """Typed deterministic evidence for one allow-listed synthetic analysis."""

    model_config = ConfigDict(extra="allow")
    capability: str
    answer: str
    reporting_period: dict[str, Any] | None = None
    facts: dict[str, Any] = Field(default_factory=dict)
    source: str
    calculation: str
    interpretation: str
    citations: list[str] = Field(default_factory=list)


class IntelligenceResponse(BaseModel):
    """Stable outer response shared by assistant, fallback, and clarification paths."""

    model_config = ConfigDict(extra="allow")
    answer: str
    mode: str
    mode_label: str
    source: str
    generated_at: datetime
    reporting_period: dict[str, Any]
    calculation: str
    facts: dict[str, Any] = Field(default_factory=dict)
    interpretation: str
    citations: list[str] = Field(default_factory=list)
    answer_kind: Literal["analytics", "product_information", "unsupported", "clarification", "execution_error"] | None = None
    conversation_id: uuid.UUID | None = None
    ai_summary: str | None = None
    ai_fallback_reason: str | None = None
    interpretation_engine: str | None = None
    planned_operations: list[str] = Field(default_factory=list)
    analysis_results: list[IntelligenceOperationEvidence] = Field(default_factory=list)
    planner_status: Literal[
        "model_not_needed", "model_used", "model_unavailable", "provider_timeout",
        "provider_error", "invalid_model_output", "rejected_model_plan",
    ]
    response_status: Literal[
        "answer_ready", "unsupported_request", "clarification_required", "deterministic_fallback_failed",
    ]
    execution_method: Literal[
        "model_planned_python", "python_analytics", "deterministic_fallback_used", "none",
    ]
    explanation_status: Literal[
        "not_attempted", "generated", "provider_timeout", "provider_error",
        "invalid_model_output", "rejected_model_output",
    ]
    model_used: bool = False
    fallback_used: bool = False


class EntityCreate(BaseModel):
    entity_type: EntityType
    full_name: str | None = Field(default=None, max_length=255)
    alias: str | None = Field(default=None, max_length=255)
    identification_reference: str | None = Field(default=None, max_length=255)
    telephone_number: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    bank_account_references: list[str] = Field(default_factory=list, max_length=20)
    address: str | None = Field(default=None, max_length=500)
    country_region: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=10000)
    incident_id: uuid.UUID | None = None
    association_role: str | None = Field(default=None, max_length=100)
    source: str | None = Field(default=None, max_length=255)
    evidence_reference: str | None = Field(default=None, max_length=255)
    confidence: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)

    @model_validator(mode="after")
    def has_identity(self):
        if not any(v and v.strip() for v in (self.full_name, self.alias, self.identification_reference, self.telephone_number, self.email)) and not any(v.strip() for v in self.bank_account_references):
            if self.entity_type != "Unknown":
                raise ValueError("Provide at least one identifying value, or select Unknown entity type")
        if self.incident_id and not (self.source and self.source.strip()):
            raise ValueError("An incident association requires a source")
        return self


class EntityUpdate(BaseModel):
    entity_type: EntityType | None = None
    full_name: str | None = Field(default=None, max_length=255)
    alias: str | None = Field(default=None, max_length=255)
    identification_reference: str | None = Field(default=None, max_length=255)
    telephone_number: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    bank_account_references: list[str] | None = Field(default=None, max_length=20)
    address: str | None = Field(default=None, max_length=500)
    country_region: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=10000)
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def not_empty(self):
        if self.model_fields_set <= {"reason"}:
            raise ValueError("At least one field must be provided")
        return self


class EntityLinkCreate(BaseModel):
    role: str | None = Field(default=None, max_length=100)
    source: str = Field(min_length=1, max_length=255)
    evidence_reference: str | None = Field(default=None, max_length=255)
    confidence: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)


class EntityAssociationRoleUpdate(BaseModel):
    role: str | None = Field(default=None, max_length=100)
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("role", "reason", mode="before")
    @classmethod
    def trim_role_update_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_role_change(self):
        if "role" not in self.model_fields_set:
            raise ValueError("Provide the incident relationship role, or leave it blank to clear it")
        return self


class EntityAssociationReview(BaseModel):
    association_status: AssociationStatus
    reason: str = Field(min_length=5, max_length=1000)
    source: str | None = Field(default=None, max_length=255)
    evidence_reference: str | None = Field(default=None, max_length=255)
    confidence: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)

    @field_validator("reason", "source", "evidence_reference", mode="before")
    @classmethod
    def trim_review_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def confirmed_requires_support(self):
        if self.association_status == "Confirmed" and (not self.source or not self.evidence_reference or self.confidence is None):
            raise ValueError("Confirmation requires a source, evidence reference and confidence")
        return self


class EntityAssociationHistoryItem(BaseModel):
    previous_status: str | None
    new_status: str
    reason: str
    evidence_reference: str | None
    changed_by: str
    changed_at: datetime


class EntityAssociationItem(BaseModel):
    incident_id: uuid.UUID
    incident_ref: str
    detection_date: date
    role: str | None
    association_status: str
    source: str | None
    evidence_reference: str | None
    confidence: str | None
    history: list[EntityAssociationHistoryItem]


class EntityListItem(BaseModel):
    id: uuid.UUID
    entity_ref: str
    entity_type: str
    full_name: str | None
    alias: str | None
    association_status: str
    first_observed_date: date | None
    last_observed_date: date | None
    incident_count: int


class EntityIndicatorAssociation(BaseModel):
    indicator_id: uuid.UUID
    indicator_type: str
    value: str


class EntityDetail(EntityListItem):
    identifiers: dict[str, list[str]]
    associated_indicators: list[EntityIndicatorAssociation] = Field(default_factory=list)
    associations: list[EntityAssociationItem]
    notes: str | None


class EntityPage(BaseModel):
    items: list[EntityListItem]
    total: int
    page: int
    page_size: int


class EntitySearch(BaseModel):
    value: str = Field(min_length=1, max_length=500)


class VictimCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    incident_id: uuid.UUID | None = None
    customer_reference: str | None = Field(default=None, max_length=100)
    account_reference: str | None = Field(default=None, max_length=100)
    telephone_number: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=500)
    branch_id: uuid.UUID | None = None
    customer_segment: str | None = Field(default=None, max_length=100)
    contact_reference: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def requires_lookup_value(self):
        if not any(v and v.strip() for v in (self.customer_reference, self.account_reference, self.telephone_number, self.email)):
            raise ValueError("Provide a customer reference, account, telephone or email for duplicate prevention")
        if not self.full_name.strip():
            raise ValueError("Customer name cannot be blank")
        return self


class VictimUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    customer_reference: str | None = Field(default=None, max_length=100)
    account_reference: str | None = Field(default=None, max_length=100)
    telephone_number: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=500)
    branch_id: uuid.UUID | None = None
    customer_segment: str | None = Field(default=None, max_length=100)
    contact_reference: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=10000)
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def not_empty(self):
        if self.model_fields_set <= {"reason"}:
            raise ValueError("At least one field must be provided")
        return self


class VictimReview(BaseModel):
    claim_status: str | None = Field(default=None, max_length=50)
    notification_status: str | None = Field(default=None, max_length=50)
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def status_required(self):
        if not ({"claim_status", "notification_status"} & self.model_fields_set):
            raise ValueError("Provide a claim or notification status to review")
        return self


class VictimLinkCreate(BaseModel):
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    reported_exposure: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=18, decimal_places=2)
    actual_loss: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=18, decimal_places=2)
    recovered_amount: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=18, decimal_places=2)
    @model_validator(mode="after")
    def valid_loss(self):
        if self.recovered_amount > self.actual_loss:
            raise ValueError("Recovered amount cannot exceed victim loss")
        return self


class VictimLinkItem(BaseModel):
    incident_id: uuid.UUID
    incident_ref: str
    currency: str | None
    reported_exposure: str | None
    actual_loss: str | None
    recovered_amount: str | None
    net_loss: str | None


class VictimIndicatorAssociation(BaseModel):
    indicator_id: uuid.UUID
    indicator_type: str
    value: str


class VictimListItem(BaseModel):
    id: uuid.UUID
    victim_ref: str
    full_name: str | None
    customer_reference: str | None
    account_reference: str | None
    telephone_number: str | None
    email: str | None = None
    address: str | None = None
    contact_reference: str | None = None
    notes: str | None = None
    branch: str | None
    branch_id: uuid.UUID | None = None
    customer_segment: str | None
    claim_status: str | None
    notification_status: str | None
    links: list[VictimLinkItem]
    associated_indicators: list[VictimIndicatorAssociation] = Field(default_factory=list)


class VictimPage(BaseModel):
    items: list[VictimListItem]
    total: int
    page: int
    page_size: int


class VictimSearch(BaseModel):
    value: str = Field(min_length=1, max_length=500)


class IndicatorCreate(BaseModel):
    indicator_type: IndicatorType
    value: str = Field(min_length=1, max_length=500)
    incident_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    entity_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    victim_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    role: str | None = Field(default=None, max_length=100)
    @model_validator(mode="after")
    def must_link(self):
        if not (self.incident_ids or self.entity_ids or self.victim_ids):
            raise ValueError("Associate the indicator with at least one incident, entity or victim")
        return self


class IndicatorSearch(BaseModel):
    indicator_type: IndicatorType
    value: str = Field(min_length=1, max_length=500)


class IndicatorLink(BaseModel):
    id: uuid.UUID
    indicator_type: str
    value: str


class IndicatorIncidentLink(BaseModel):
    id: uuid.UUID
    incident_ref: str
    relationship_sources: list[str] = Field(default_factory=list)


class IndicatorSearchResult(BaseModel):
    found: bool
    indicator_id: uuid.UUID | None = None
    indicator_type: str
    value: str | None
    incident_count: int
    incident_refs: list[str]
    incident_links: list[IndicatorIncidentLink] = Field(default_factory=list)
    first_observed_date: date | None
    last_observed_date: date | None
    entities: list[dict[str, str]]
    victims: list[str]
    victim_profiles: list[dict[str, str]] = Field(default_factory=list)
    related_indicators: list[IndicatorLink]
    financial_exposure_by_currency: list[dict[str, str | None]]
