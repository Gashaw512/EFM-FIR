import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Entity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Individual or organization associated with an incident. Association is a reviewable status, not a verdict."""

    __tablename__ = "entities"

    entity_ref: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(20), nullable=False)  # Individual | Organization | Unknown
    full_name: Mapped[str | None] = mapped_column(String(255))
    alias: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(String(500))
    country_region: Mapped[str | None] = mapped_column(String(100))
    first_observed_date: Mapped[date | None] = mapped_column(Date)
    last_observed_date: Mapped[date | None] = mapped_column(Date)
    association_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Unverified", index=True)
    internal_notes: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), nullable=False)


class EntityIdentifier(UUIDPrimaryKeyMixin, Base):
    """Sensitive identifiers are stored encrypted; exact lookup uses a keyed HMAC index."""

    __tablename__ = "entity_identifiers"
    __table_args__ = (UniqueConstraint("entity_id", "identifier_type", "lookup_hmac", name="uq_entity_identifier"),)

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    identifier_type: Mapped[str] = mapped_column(String(30), nullable=False)  # phone, email, account, device, id_ref...
    value_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    lookup_hmac: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IncidentEntity(Base):
    __tablename__ = "incident_entities"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True
    )
    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Victim(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "victims"

    victim_ref: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    customer_reference: Mapped[str | None] = mapped_column(String(100), index=True)  # bank-approved identifier
    full_name_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    account_reference_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    account_reference_hmac: Mapped[str | None] = mapped_column(String(64), index=True)
    phone_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    phone_hmac: Mapped[str | None] = mapped_column(String(64), index=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("branches.id"))
    customer_segment: Mapped[str | None] = mapped_column(String(100))
    notification_status: Mapped[str | None] = mapped_column(String(50))
    claim_status: Mapped[str | None] = mapped_column(String(50))
    supporting_document_reference: Mapped[str | None] = mapped_column(String(200))
    internal_notes: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id"), nullable=False)


class IncidentVictim(Base):
    __tablename__ = "incident_victims"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True
    )
    victim_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("victims.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    reported_exposure: Mapped[float | None] = mapped_column(Numeric(18, 2))
    actual_loss: Mapped[float | None] = mapped_column(Numeric(18, 2))
    recovered_amount: Mapped[float | None] = mapped_column(Numeric(18, 2))
