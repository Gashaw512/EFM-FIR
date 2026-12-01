import uuid

from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class FraudType(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "fraud_types"
    __table_args__ = (
        UniqueConstraint("code", name="uq_fraud_types_code"),
        CheckConstraint("code IS NULL OR code ~ '^[A-Z0-9]{2,10}$'", name="ck_fraud_types_code_format"),
        CheckConstraint("next_incident_sequence >= 1", name="ck_fraud_types_next_incident_sequence_positive"),
    )

    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_incident_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1, server_default="1")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class FraudSubtype(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "fraud_subtypes"
    __table_args__ = (UniqueConstraint("fraud_type_id", "name", name="uq_fraud_subtypes_type_name"),)

    fraud_type_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fraud_types.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class IncidentSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "incident_sources"

    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class IncidentStatus(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "incident_statuses"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    is_terminal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Branch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "branches"

    code: Mapped[str | None] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
