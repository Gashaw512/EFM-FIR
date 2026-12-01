import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


def _clean_code(value: str) -> str:
    return value.strip().upper()


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=4000)
    effective_from: date
    effective_to: date | None = None
    source: Literal["manual"] = "manual"

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        return _clean_code(value) if isinstance(value, str) else value

    @field_validator("name", "source", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_name(self):
        if not self.name:
            raise ValueError("Department name is required")
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("Effective end date must not precede start date")
        return self


class DepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=4000)
    is_active: bool | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("name", "reason", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_change(self):
        if not self.model_fields_set - {"reason"}:
            raise ValueError("At least one department field must be changed")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("Effective end date must not precede start date")
        return self


class MembershipCreate(BaseModel):
    user_id: uuid.UUID
    effective_from: date
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value


class MembershipEnd(BaseModel):
    effective_to: date
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value


class ScenarioCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    fraud_type_id: uuid.UUID
    fraud_subtype_id: uuid.UUID | None = None
    effective_from: date
    effective_to: date | None = None
    handling_guidance: str | None = Field(default=None, max_length=8000)

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        return _clean_code(value) if isinstance(value, str) else value

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_window(self):
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("Effective end date must not precede start date")
        if not self.name:
            raise ValueError("Scenario name is required")
        return self


class ScenarioUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    fraud_type_id: uuid.UUID | None = None
    fraud_subtype_id: uuid.UUID | None = None
    is_active: bool | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    handling_guidance: str | None = Field(default=None, max_length=8000)
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("name", "reason", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_change(self):
        if not self.model_fields_set - {"reason"}:
            raise ValueError("At least one scenario field must be changed")
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("Effective end date must not precede start date")
        return self


class OwnershipChange(BaseModel):
    primary_department_id: uuid.UUID | None
    supporting_department_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    effective_from: date
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def unique_supporting(self):
        if len(set(self.supporting_department_ids)) != len(self.supporting_department_ids):
            raise ValueError("Supporting departments must be unique")
        if self.primary_department_id is None and self.supporting_department_ids:
            raise ValueError("Supporting departments require a primary Fraud Type ownership mapping")
        if self.primary_department_id is not None and self.primary_department_id in self.supporting_department_ids:
            raise ValueError("Primary department cannot also be supporting")
        if self.supporting_department_ids:
            raise ValueError("Supporting departments are assigned through incident-specific coordination requests")
        return self


class DepartmentFraudTypeSummary(BaseModel):
    id: uuid.UUID
    name: str
    mapping_status: Literal["configured", "needs_review"] = "configured"


class DepartmentOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    source: str
    is_active: bool
    effective_from: date
    effective_to: date | None
    active_member_count: int = 0
    primary_fraud_types: list[DepartmentFraudTypeSummary] = Field(default_factory=list)
    supporting_fraud_types: list[DepartmentFraudTypeSummary] = Field(default_factory=list)


class MembershipOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    username: str
    full_name: str
    is_active: bool
    effective_from: date
    effective_to: date | None


class MembershipCandidateOut(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str


class MembershipHistoryOut(BaseModel):
    id: uuid.UUID
    action: str
    reason: str
    previous_value: dict | None
    new_value: dict | None
    actor: str
    occurred_at: datetime


class ScenarioOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    fraud_type_id: uuid.UUID
    fraud_type_name: str
    fraud_subtype_id: uuid.UUID | None
    fraud_subtype_name: str | None
    is_active: bool
    effective_from: date
    effective_to: date | None
    handling_guidance: str | None
    primary_department_id: uuid.UUID | None = None
    primary_department_name: str | None = None
    supporting_departments: list[dict] = Field(default_factory=list)


class OwnershipHistoryOut(BaseModel):
    id: uuid.UUID
    primary_department_id: uuid.UUID
    primary_department_name: str
    supporting_departments: list[dict]
    effective_from: date
    effective_to: date | None
    change_reason: str
    changed_by: str
    created_at: datetime


class FraudTypeOwnershipOut(BaseModel):
    fraud_type_id: uuid.UUID
    fraud_type_name: str
    primary_department_id: uuid.UUID | None = None
    primary_department_name: str | None = None
    supporting_departments: list[dict] = Field(default_factory=list)
    effective_from: date | None = None
    effective_to: date | None = None
    needs_review: bool = False
    legacy_mappings: list[dict] = Field(default_factory=list)


class FraudTypeOwnershipHistoryOut(BaseModel):
    id: uuid.UUID
    primary_department_id: uuid.UUID
    primary_department_name: str
    supporting_departments: list[dict]
    effective_from: date
    effective_to: date | None
    change_reason: str
    changed_by: str
    legacy_source: str | None = None
    created_at: datetime
