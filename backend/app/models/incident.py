import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Incident(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "incidents"
    __table_args__ = (UniqueConstraint("registration_request_id", name="uq_incidents_registration_request_id"),)

    incident_ref: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)  # backend-generated
    external_reference: Mapped[str | None] = mapped_column(String(100))  # manual note only, no system link
    registration_request_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    registration_payload_hash: Mapped[str | None] = mapped_column(String(64))

    incident_date: Mapped[date | None] = mapped_column(Date, index=True)
    date_detected: Mapped[date | None] = mapped_column(Date)
    date_reported: Mapped[date | None] = mapped_column(Date)

    fraud_type_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fraud_types.id"), nullable=True, index=True
    )
    fraud_subtype_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_subtypes.id"))
    fraud_scenario_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_scenarios.id", ondelete="RESTRICT"), index=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("incident_sources.id"))
    status_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incident_statuses.id"), nullable=True, index=True
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("branches.id"), index=True)

    reporting_department: Mapped[str | None] = mapped_column(String(150))
    reporting_officer: Mapped[str | None] = mapped_column(String(150))
    brief_description: Mapped[str | None] = mapped_column(String(500))
    severity: Mapped[str | None] = mapped_column(String(20))
    control_gap_identified: Mapped[str | None] = mapped_column(Text)
    detailed_description: Mapped[str | None] = mapped_column(Text)
    detection_method: Mapped[str | None] = mapped_column(String(200))
    fraud_channel: Mapped[str | None] = mapped_column(String(100))
    incident_location: Mapped[str | None] = mapped_column(String(200))
    transaction_reference: Mapped[str | None] = mapped_column(String(100))
    investigation_status: Mapped[str | None] = mapped_column(String(100))
    is_confirmed_fraud: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false", index=True)

    assigned_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("app_users.id"), index=True
    )
    registered_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), nullable=False)
    last_updated_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"))


class FinancialImpact(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One financial record per incident. Outstanding loss is derived, never stored."""

    __tablename__ = "financial_impacts"
    __table_args__ = (
        UniqueConstraint("incident_id", name="uq_financial_impacts_incident_id"),
        CheckConstraint("attempted_amount >= 0", name="attempted_nonneg"),
        CheckConstraint("successful_amount >= 0", name="successful_nonneg"),
        CheckConstraint("total_exposure >= 0", name="exposure_nonneg"),
        CheckConstraint("actual_loss >= 0", name="loss_nonneg"),
        CheckConstraint("recovered_amount >= 0", name="recovered_nonneg"),
        CheckConstraint("recovered_amount <= actual_loss OR adjustment_note IS NOT NULL", name="recovery_within_loss"),
    )

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    currency: Mapped[str | None] = mapped_column(String(3))
    attempted_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    successful_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    total_exposure: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    actual_loss: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    recovered_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    adjustment_note: Mapped[str | None] = mapped_column(Text)  # authorized correction justifying recovery > loss


class IncidentStatusHistory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "incident_status_history"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("incident_statuses.id"))
    to_status_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incident_statuses.id"), nullable=False
    )
    changed_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)


class RelatedIncident(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "related_incidents"
    __table_args__ = (
        UniqueConstraint("incident_id", "related_incident_id", "relationship_type", name="uq_related_incidents_pair"),
        CheckConstraint("incident_id <> related_incident_id", name="no_self_link"),
    )

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    related_incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(50), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class InvestigationNote(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "investigation_notes"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    note_type: Mapped[str] = mapped_column(String(50), nullable=False)  # note, finding, action, conclusion
    body: Mapped[str] = mapped_column(Text, nullable=False)
    follow_up_date: Mapped[date | None] = mapped_column(Date)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class EvidenceMetadata(UUIDPrimaryKeyMixin, Base):
    """Metadata only. Files live in bank-approved storage outside any public directory."""

    __tablename__ = "evidence_metadata"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(100))
    sha256: Mapped[str | None] = mapped_column(String(64))
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Application-written audit event; database-level append-only enforcement is not configured here."""

    __tablename__ = "audit_logs"

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    record_type: Mapped[str] = mapped_column(String(100), nullable=False)
    record_ref: Mapped[str | None] = mapped_column(String(100), index=True)
    previous_value: Mapped[dict | None] = mapped_column(JSONB)
    new_value: Mapped[dict | None] = mapped_column(JSONB)
    details: Mapped[str | None] = mapped_column(Text)
