"""Move department ownership to the existing FraudType classification.

Revision ID: 0012
Revises: 0011

Legacy fraud scenario and incident links remain intact. Ownership rows are
copied with source references so historical configurations are preserved.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fraud_type_ownership",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fraud_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("primary_department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date()),
        sa.Column("change_reason", sa.String(500), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("legacy_scenario_id", postgresql.UUID(as_uuid=True)),
        sa.Column("legacy_ownership_id", postgresql.UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_fraud_type_ownership"),
        sa.UniqueConstraint("legacy_ownership_id", name="uq_fraud_type_ownership_legacy_source"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        sa.ForeignKeyConstraint(["fraud_type_id"], ["fraud_types.id"], ondelete="RESTRICT", name="fk_fraud_type_ownership_fraud_type_id_fraud_types"),
        sa.ForeignKeyConstraint(["primary_department_id"], ["departments.id"], ondelete="RESTRICT", name="fk_fraud_type_ownership_primary_department_id_departments"),
        sa.ForeignKeyConstraint(["created_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_fraud_type_ownership_created_by_id_app_users"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_fraud_type_ownership_updated_by_id_app_users"),
        sa.ForeignKeyConstraint(["legacy_scenario_id"], ["fraud_scenarios.id"], ondelete="RESTRICT", name="fk_fraud_type_ownership_legacy_scenario_id_fraud_scenarios"),
        sa.ForeignKeyConstraint(["legacy_ownership_id"], ["fraud_scenario_ownership.id"], ondelete="RESTRICT", name="fk_ftown_legacy_ownership"),
    )
    op.create_index("ix_fraud_type_ownership_fraud_type_id", "fraud_type_ownership", ["fraud_type_id"])
    op.create_index("ix_fraud_type_ownership_type_period", "fraud_type_ownership", ["fraud_type_id", "effective_from", "effective_to"])
    op.create_index("uq_fraud_type_ownership_direct_start", "fraud_type_ownership", ["fraud_type_id", "effective_from"], unique=True, postgresql_where=sa.text("legacy_ownership_id IS NULL"))
    op.create_index("uq_fraud_type_ownership_direct_current", "fraud_type_ownership", ["fraud_type_id"], unique=True, postgresql_where=sa.text("legacy_ownership_id IS NULL AND effective_to IS NULL"))

    op.create_table(
        "fraud_type_supporting_departments",
        sa.Column("ownership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("ownership_id", "department_id", name="pk_fraud_type_supporting_departments"),
        sa.ForeignKeyConstraint(["ownership_id"], ["fraud_type_ownership.id"], ondelete="RESTRICT", name="fk_fraud_type_support_ownership_id"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT", name="fk_fraud_type_support_department_id"),
    )
    op.create_index("ix_fraud_type_supporting_department_id", "fraud_type_supporting_departments", ["department_id"])

    # Preserve every legacy ownership version and its subtype-specific source.
    # Multiple old scenarios can map to one type with overlapping histories;
    # these remain marked as legacy and are surfaced as a conflict for review,
    # never silently collapsed or treated as an authoritative current owner.
    op.execute(sa.text("""
        INSERT INTO fraud_type_ownership (
            id, fraud_type_id, primary_department_id, effective_from, effective_to,
            change_reason, created_by_id, updated_by_id, legacy_scenario_id,
            legacy_ownership_id, created_at, updated_at
        )
        SELECT own.id, scenario.fraud_type_id, own.primary_department_id,
            own.effective_from, own.effective_to, own.change_reason,
            own.created_by_id, own.updated_by_id, scenario.id, own.id,
            own.created_at, own.updated_at
        FROM fraud_scenario_ownership AS own
        JOIN fraud_scenarios AS scenario ON scenario.id = own.scenario_id
        ORDER BY own.created_at, own.id
    """))
    op.execute(sa.text("""
        INSERT INTO fraud_type_supporting_departments (ownership_id, department_id)
        SELECT own.id, support.department_id
        FROM fraud_scenario_supporting_departments AS support
        JOIN fraud_type_ownership AS own ON own.legacy_ownership_id = support.ownership_id
    """))

    # Retire grants that only exposed the duplicate scenario administration
    # endpoints. Keep the permission catalog rows for historical traceability.
    op.execute(sa.text("""
        DELETE FROM role_permissions AS rp
        USING permissions AS permission
        WHERE rp.permission_id = permission.id
          AND permission.code IN ('fraud_scenario.manage', 'fraud_scenario.ownership.manage')
    """))


def downgrade() -> None:
    raise RuntimeError("Revision 0012 is forward-only to preserve migrated ownership history.")
