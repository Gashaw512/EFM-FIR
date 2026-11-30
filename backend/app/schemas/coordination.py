from datetime import date, datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field, field_validator


Priority = Literal["Low", "Normal", "High", "Urgent"]
TicketStatus = Literal["Draft", "Submitted", "Assigned", "In Progress", "Response Submitted", "Clarification Requested", "Reviewed", "Closed", "Reopened", "Withdrawn"]


class CoordinationCreate(BaseModel):
    incident_id: uuid.UUID
    department_id: uuid.UUID
    assigned_user_id: uuid.UUID | None = None
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=10000)
    priority: Priority = "Normal"
    due_date: date | None = None
    routing_reason: str | None = Field(default=None, max_length=500)

    @field_validator("subject", "description", "routing_reason", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class CoordinationAssignmentChange(BaseModel):
    department_id: uuid.UUID
    assigned_user_id: uuid.UUID | None = None
    due_date: date | None = None
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value


class CoordinationResponseCreate(BaseModel):
    response: str = Field(min_length=5, max_length=20000)

    @field_validator("response", mode="before")
    @classmethod
    def trim_response(cls, value):
        return value.strip() if isinstance(value, str) else value


class CoordinationReviewCreate(BaseModel):
    decision: Literal["Accepted", "Clarification Requested"]
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value


class CoordinationAction(BaseModel):
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value


class CoordinationRequestUpdate(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=10000)
    priority: Priority
    due_date: date | None = None
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("subject", "description", "reason", mode="before")
    @classmethod
    def trim_values(cls, value):
        return value.strip() if isinstance(value, str) else value


class CoordinationAttachmentOut(BaseModel):
    attachment_id: uuid.UUID
    evidence_ref: str
    original_filename: str
    detected_media_type: str
    file_size: int
    sha256: str
    uploaded_by: str
    uploaded_at: datetime
    scan_status: str
    lifecycle_status: str
    scan_message: str
    withdrawn: bool = False
    can_withdraw: bool = False


class CoordinationResponseOut(BaseModel):
    id: uuid.UUID
    sequence: int
    response: str
    author: str
    submitted_at: datetime
    attachments: list[CoordinationAttachmentOut] = Field(default_factory=list)


class CoordinationAssignmentOut(BaseModel):
    id: uuid.UUID
    department_id: uuid.UUID
    department_name: str
    assigned_user_name: str | None
    assigned_by: str
    effective_from: datetime
    effective_to: datetime | None
    due_date: date | None
    reason: str


class CoordinationEventOut(BaseModel):
    id: uuid.UUID
    event: str
    previous_status: str | None
    new_status: str | None
    reason: str | None
    actor: str
    occurred_at: datetime
    event_metadata: dict | None = None


class CoordinationDepartmentOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str


class CoordinationMemberOut(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str


class CoordinationRequestOut(BaseModel):
    id: uuid.UUID
    request_ref: str
    incident_id: uuid.UUID | None
    incident_ref: str
    subject: str
    description: str
    priority: Priority
    status: TicketStatus
    due_date: date | None
    overdue: bool
    requested_by: str
    created_at: datetime
    last_activity_at: datetime | None = None
    updated_at: datetime
    assignments: list[CoordinationAssignmentOut]
    responses: list[CoordinationResponseOut]
    events: list[CoordinationEventOut]
    attachments: list[CoordinationAttachmentOut] = Field(default_factory=list)
    can_respond: bool = False
    can_review: bool = False
    can_reassign: bool = False
    can_close: bool = False
    can_reopen: bool = False
    can_edit: bool = False
    can_withdraw: bool = False


class CoordinationRequestSummaryOut(BaseModel):
    id: uuid.UUID
    request_ref: str
    incident_id: uuid.UUID | None
    incident_ref: str
    subject: str
    priority: Priority
    status: TicketStatus
    due_date: date | None
    overdue: bool
    receiving_department: str | None
    assigned_to: str | None
    requested_by: str
    created_at: datetime
    last_activity_at: datetime | None = None


class CoordinationRequestPageOut(BaseModel):
    items: list[CoordinationRequestSummaryOut]
    total: int
    page: int
    page_size: int


class CoordinationDepartmentCount(BaseModel):
    department: str
    request_count: int
    overdue_count: int


class CoordinationSummaryOut(BaseModel):
    generated_at: datetime
    period_start: date | None
    period_end: date | None
    request_count: int
    incident_count: int
    open_request_count: int
    overdue_request_count: int
    awaiting_department_response_count: int
    awaiting_efm_review_count: int
    clarification_count: int
    closed_request_count: int
    reassigned_request_count: int
    average_first_response_days: str | None
    average_closure_days: str | None
    by_department: list[CoordinationDepartmentCount]

