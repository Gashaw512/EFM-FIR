import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Department(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("code", name="uq_departments_code"),
        UniqueConstraint("name", name="uq_departments_name"),
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        Index("ix_departments_active_name", "is_active", "name"),
        Index("uq_departments_name_ci", text("lower(name)"), unique=True),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="manual", server_default="manual")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)


class DepartmentMembership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "department_memberships"
    __table_args__ = (
        UniqueConstraint("department_id", "user_id", "effective_from", name="uq_department_membership_start"),
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        Index("uq_department_memberships_one_active", "department_id", "user_id", unique=True,
              postgresql_where=text("is_active = true AND effective_to IS NULL")),
        Index("ix_department_memberships_active_user", "user_id", "is_active"),
    )

    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False, index=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)


class DepartmentMembershipHistory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "department_membership_history"

    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False, index=True)
    membership_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(
        "department_memberships.id", ondelete="RESTRICT", name="fk_dept_membership_history_membership_id"
    ), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    previous_value: Mapped[dict | None] = mapped_column(JSONB)
    new_value: Mapped[dict | None] = mapped_column(JSONB)
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FraudScenario(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "fraud_scenarios"
    __table_args__ = (
        UniqueConstraint("code", name="uq_fraud_scenarios_code"),
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        Index("ix_fraud_scenarios_filter_active", "fraud_type_id", "fraud_subtype_id", "is_active"),
    )

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    fraud_type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_types.id", ondelete="RESTRICT"), nullable=False, index=True)
    fraud_subtype_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_subtypes.id", ondelete="RESTRICT"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    handling_guidance: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)


class FraudScenarioOwnership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versioned ownership snapshot; each row preserves the previous mapping."""
    __tablename__ = "fraud_scenario_ownership"
    __table_args__ = (
        UniqueConstraint("scenario_id", "effective_from", name="uq_scenario_ownership_start"),
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_scenarios.id", ondelete="RESTRICT"), nullable=False, index=True)
    primary_department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    change_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)


class FraudScenarioSupportingDepartment(Base):
    __tablename__ = "fraud_scenario_supporting_departments"
    __table_args__ = (
        Index("ix_fraud_scenario_supporting_department_id", "department_id"),
    )

    ownership_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(
        "fraud_scenario_ownership.id", ondelete="RESTRICT", name="fk_scenario_support_ownership_id"
    ), primary_key=True)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(
        "departments.id", ondelete="RESTRICT", name="fk_scenario_support_department_id"
    ), primary_key=True)


class FraudTypeOwnership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Effective-dated primary/supporting ownership for an existing FraudType.

    Legacy scenario ownership is copied with its source IDs so conflicting
    historical mappings can be reviewed without losing the original records.
    New ownership rows have no legacy source IDs.
    """
    __tablename__ = "fraud_type_ownership"
    __table_args__ = (
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        UniqueConstraint("legacy_ownership_id", name="uq_fraud_type_ownership_legacy_source"),
        Index("ix_fraud_type_ownership_type_period", "fraud_type_id", "effective_from", "effective_to"),
        Index("uq_fraud_type_ownership_direct_start", "fraud_type_id", "effective_from", unique=True,
              postgresql_where=text("legacy_ownership_id IS NULL")),
        Index("uq_fraud_type_ownership_direct_current", "fraud_type_id", unique=True,
              postgresql_where=text("legacy_ownership_id IS NULL AND effective_to IS NULL")),
    )

    fraud_type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_types.id", ondelete="RESTRICT"), nullable=False, index=True)
    primary_department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)
    change_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    updated_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False)
    legacy_scenario_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_scenarios.id", ondelete="RESTRICT"))
    legacy_ownership_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey(
        "fraud_scenario_ownership.id", ondelete="RESTRICT", name="fk_ftown_legacy_ownership"
    ))


class FraudTypeSupportingDepartment(Base):
    __tablename__ = "fraud_type_supporting_departments"
    __table_args__ = (Index("ix_fraud_type_supporting_department_id", "department_id"),)

    ownership_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("fraud_type_ownership.id", ondelete="RESTRICT", name="fk_fraud_type_support_ownership_id"), primary_key=True)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT", name="fk_fraud_type_support_department_id"), primary_key=True)
