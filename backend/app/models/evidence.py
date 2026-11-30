import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin


class EvidenceObject(UUIDPrimaryKeyMixin, Base):
    """Private, immutable uploaded file metadata. Storage keys never leave the service."""

    __tablename__ = "evidence_objects"
    __table_args__ = (
        CheckConstraint("file_size > 0", name="file_size_positive"),
        CheckConstraint("scan_status IN ('scanning', 'awaiting_scan', 'clean', 'rejected', 'failed')", name="scan_status_valid"),
        CheckConstraint("lifecycle_status IN ('quarantined', 'available', 'rejected')", name="lifecycle_status_valid"),
        CheckConstraint("lifecycle_status <> 'available' OR scan_status = 'clean'", name="available_requires_clean_scan"),
    )

    evidence_ref: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    detected_media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    scan_status: Mapped[str] = mapped_column(String(24), nullable=False, default="awaiting_scan")
    lifecycle_status: Mapped[str] = mapped_column(String(24), nullable=False, default="quarantined")
    scan_error_code: Mapped[str | None] = mapped_column(String(32))
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IncidentEvidence(Base):
    """Explicit ownership link; current increment supports incident owners only."""

    __tablename__ = "incident_evidence"
    __table_args__ = (
        UniqueConstraint("incident_id", "content_sha256", name="uq_incident_evidence_content_hash"),
        CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", name="content_sha256_format"),
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="RESTRICT"), primary_key=True)
    evidence_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("evidence_objects.id", ondelete="RESTRICT"), primary_key=True, index=True)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    linked_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
