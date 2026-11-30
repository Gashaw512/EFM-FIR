import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CoordinationRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "coordination_requests"
    __table_args__ = (
        UniqueConstraint("request_ref", name="uq_coordination_requests_request_ref"),
        CheckConstraint("priority IN ('Low', 'Normal', 'High', 'Urgent')", name="priority_valid"),
        CheckConstraint("status IN ('Draft', 'Submitted', 'Assigned', 'In Progress', 'Response Submitted', 'Clarification Requested', 'Reviewed', 'Closed', 'Reopened', 'Withdrawn')", name="status_valid"),
        Index("ix_coordination_requests_status_due", "status", "due_date"),
        Index("ix_coordination_requests_incident_created", "incident_id", "created_at"),
    )

    request_ref: Mapped[str] = mapped_column(String(40), nullable=False)
    incident_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="RESTRICT"), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="Normal")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Draft")
    due_date: Mapped[date | None] = mapped_column(Date)
    requested_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False, index=True)
    closed_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closure_reason: Mapped[str | None] = mapped_column(String(500))


class CoordinationAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "coordination_assignments"
    __table_args__ = (
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        Index("uq_coordination_assignments_current", "request_id", unique=True, postgresql_where=text("effective_to IS NULL")),
        Index("ix_coordination_assignments_department_user", "department_id", "assigned_user_id", "effective_to"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("coordination_requests.id", ondelete="RESTRICT"), nullable=False, index=True)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), index=True)
    assigned_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_date: Mapped[date | None] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)


class CoordinationResponse(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "coordination_responses"
    __table_args__ = (
        UniqueConstraint("request_id", "sequence", name="uq_coordination_response_sequence"),
        UniqueConstraint("id", "request_id", name="uq_coordination_response_id_request"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("coordination_requests.id", ondelete="RESTRICT"), nullable=False, index=True)
    assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(
        "coordination_assignments.id", ondelete="RESTRICT", name="fk_coord_response_assignment_id"
    ), nullable=False)
    author_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    response_text: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CoordinationAttachment(UUIDPrimaryKeyMixin, Base):
    """Explicit request/response link to a private, scanned evidence object."""

    __tablename__ = "coordination_attachments"
    __table_args__ = (
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        CheckConstraint("(withdrawn_at IS NULL AND withdrawn_by_id IS NULL AND withdrawal_reason IS NULL) OR (withdrawn_at IS NOT NULL AND withdrawn_by_id IS NOT NULL AND withdrawal_reason IS NOT NULL)", name="withdrawal_complete"),
        Index("uq_coordination_attachment_request_hash", "request_id", "sha256", unique=True, postgresql_where=text("response_id IS NULL AND withdrawn_at IS NULL")),
        Index("uq_coordination_attachment_response_hash", "response_id", "sha256", unique=True, postgresql_where=text("response_id IS NOT NULL AND withdrawn_at IS NULL")),
        ForeignKeyConstraint(["response_id", "request_id"],
            ["coordination_responses.id", "coordination_responses.request_id"], ondelete="RESTRICT"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("coordination_requests.id", ondelete="RESTRICT"), nullable=False, index=True)
    response_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    evidence_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("evidence_objects.id", ondelete="RESTRICT"), nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"))
    withdrawal_reason: Mapped[str | None] = mapped_column(String(500))


class CoordinationEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "coordination_events"

    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("coordination_requests.id", ondelete="RESTRICT"), nullable=False, index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    event: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(32))
    new_status: Mapped[str | None] = mapped_column(String(32))
    reason: Mapped[str | None] = mapped_column(String(500))
    event_metadata: Mapped[dict | None] = mapped_column(JSONB)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CoordinationReview(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "coordination_reviews"
    __table_args__ = (
        CheckConstraint("decision IN ('Accepted', 'Clarification Requested')", name="decision_valid"),
        Index("ix_coordination_reviews_response_created", "response_id", "created_at"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("coordination_requests.id", ondelete="RESTRICT"), nullable=False, index=True)
    response_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("coordination_responses.id", ondelete="RESTRICT"), nullable=False, index=True)
    reviewer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
