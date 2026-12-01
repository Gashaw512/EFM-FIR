"""Add configurable departments, membership, fraud scenarios and ownership history.

Revision ID: 0010
Revises: 0009
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("source", sa.String(40), server_default="manual", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date()),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_departments"),
        sa.UniqueConstraint("code", name="uq_departments_code"),
        sa.UniqueConstraint("name", name="uq_departments_name"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        sa.ForeignKeyConstraint(["created_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_departments_created_by_id_app_users"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_departments_updated_by_id_app_users"),
    )
    op.create_index("ix_departments_active_name", "departments", ["is_active", "name"])
    op.create_index("uq_departments_name_ci", "departments", [sa.text("lower(name)")], unique=True)

    op.create_table(
        "department_memberships",
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date()),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_department_memberships"),
        sa.UniqueConstraint("department_id", "user_id", "effective_from", name="uq_department_membership_start"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT", name="fk_department_memberships_department_id_departments"),
        sa.ForeignKeyConstraint(["user_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_department_memberships_user_id_app_users"),
        sa.ForeignKeyConstraint(["created_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_department_memberships_created_by_id_app_users"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_department_memberships_updated_by_id_app_users"),
    )
    op.create_index("ix_department_memberships_department_id", "department_memberships", ["department_id"])
    op.create_index("ix_department_memberships_user_id", "department_memberships", ["user_id"])
    op.create_index("ix_department_memberships_active_user", "department_memberships", ["user_id", "is_active"])
    op.create_index("uq_department_memberships_one_active", "department_memberships", ["department_id", "user_id"],
                    unique=True, postgresql_where=sa.text("is_active = true AND effective_to IS NULL"))

    op.create_table(
        "department_membership_history",
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("membership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("previous_value", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("new_value", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_department_membership_history"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT", name="fk_department_membership_history_department_id_departments"),
        sa.ForeignKeyConstraint(["user_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_department_membership_history_user_id_app_users"),
        sa.ForeignKeyConstraint(["membership_id"], ["department_memberships.id"], ondelete="RESTRICT", name="fk_dept_membership_history_membership_id"),
        sa.ForeignKeyConstraint(["actor_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_department_membership_history_actor_id_app_users"),
    )
    op.create_index("ix_department_membership_history_department_id", "department_membership_history", ["department_id"])
    op.create_index("ix_department_membership_history_user_id", "department_membership_history", ["user_id"])

    op.create_table(
        "fraud_scenarios",
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("fraud_type_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("fraud_subtype_id", postgresql.UUID(as_uuid=True)),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date()),
        sa.Column("handling_guidance", sa.Text()),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_fraud_scenarios"),
        sa.UniqueConstraint("code", name="uq_fraud_scenarios_code"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        sa.ForeignKeyConstraint(["fraud_type_id"], ["fraud_types.id"], ondelete="RESTRICT", name="fk_fraud_scenarios_fraud_type_id_fraud_types"),
        sa.ForeignKeyConstraint(["fraud_subtype_id"], ["fraud_subtypes.id"], ondelete="RESTRICT", name="fk_fraud_scenarios_fraud_subtype_id_fraud_subtypes"),
        sa.ForeignKeyConstraint(["created_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_fraud_scenarios_created_by_id_app_users"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_fraud_scenarios_updated_by_id_app_users"),
    )
    op.create_index("ix_fraud_scenarios_fraud_type_id", "fraud_scenarios", ["fraud_type_id"])
    op.create_index("ix_fraud_scenarios_fraud_subtype_id", "fraud_scenarios", ["fraud_subtype_id"])
    op.create_index("ix_fraud_scenarios_filter_active", "fraud_scenarios", ["fraud_type_id", "fraud_subtype_id", "is_active"])
    op.add_column("incidents", sa.Column("fraud_scenario_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_incidents_fraud_scenario_id_fraud_scenarios", "incidents", "fraud_scenarios", ["fraud_scenario_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_incidents_fraud_scenario_id", "incidents", ["fraud_scenario_id"])

    op.create_table(
        "fraud_scenario_ownership",
        sa.Column("scenario_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("primary_department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_to", sa.Date()),
        sa.Column("change_reason", sa.String(500), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_fraud_scenario_ownership"),
        sa.UniqueConstraint("scenario_id", "effective_from", name="uq_scenario_ownership_start"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        sa.ForeignKeyConstraint(["scenario_id"], ["fraud_scenarios.id"], ondelete="RESTRICT", name="fk_fraud_scenario_ownership_scenario_id_fraud_scenarios"),
        sa.ForeignKeyConstraint(["primary_department_id"], ["departments.id"], ondelete="RESTRICT", name="fk_fraud_scenario_ownership_primary_department_id_departments"),
        sa.ForeignKeyConstraint(["created_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_fraud_scenario_ownership_created_by_id_app_users"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_fraud_scenario_ownership_updated_by_id_app_users"),
    )
    op.create_index("ix_fraud_scenario_ownership_scenario_id", "fraud_scenario_ownership", ["scenario_id"])

    op.create_table(
        "fraud_scenario_supporting_departments",
        sa.Column("ownership_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("ownership_id", "department_id", name="pk_fraud_scenario_supporting_departments"),
        sa.ForeignKeyConstraint(["ownership_id"], ["fraud_scenario_ownership.id"], ondelete="RESTRICT", name="fk_scenario_support_ownership_id"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT", name="fk_scenario_support_department_id"),
    )
    op.create_index("ix_fraud_scenario_supporting_department_id", "fraud_scenario_supporting_departments", ["department_id"])

    permission_descriptions = {
        "department.manage": "Create, update, and deactivate organizational departments",
        "department.membership.manage": "Manage effective-dated department membership",
        "fraud_scenario.manage": "Create and manage fraud scenario definitions",
        "fraud_scenario.ownership.manage": "Configure and review fraud scenario department ownership",
    }
    for code, description in permission_descriptions.items():
        op.execute(sa.text("INSERT INTO permissions (id, code, description) VALUES (gen_random_uuid(), :code, :description) ON CONFLICT (code) DO NOTHING").bindparams(code=code, description=description))
    op.execute(sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.name = 'System Administrator'
          AND p.code IN ('department.manage', 'department.membership.manage', 'fraud_scenario.manage', 'fraud_scenario.ownership.manage')
        ON CONFLICT DO NOTHING
    """))


def downgrade() -> None:
    raise RuntimeError("Revision 0010 is forward-only to preserve department, scenario, and incident history.")
