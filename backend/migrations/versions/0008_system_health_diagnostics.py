"""Persist administrator-run System Health diagnostic snapshots.

Revision ID: 0008
Revises: 0007
"""
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_health_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("initiated_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("overall_status", sa.String(length=16), nullable=False),
        sa.Column("passed_count", sa.Integer(), nullable=False),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("failed_count", sa.Integer(), nullable=False),
        sa.Column("checks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("logs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(["initiated_by_id"], ["app_users.id"], ondelete="RESTRICT",
                                name="fk_system_health_runs_initiated_by_id_app_users"),
        sa.PrimaryKeyConstraint("id", name="pk_system_health_runs"),
    )
    op.create_index("ix_system_health_runs_completed_at", "system_health_runs", ["completed_at"])

    # Add the explicit least-privilege permission and grant it only to the existing
    # System Administrator role. If reference/RBAC seeding has not yet run, the
    # normal idempotent seed process will attach it after creating the role.
    permission_id = uuid.uuid4()
    op.execute(sa.text("""
        INSERT INTO permissions (id, code, description)
        VALUES (:id, 'system.health.manage', 'Run and review server and application diagnostics')
        ON CONFLICT (code) DO NOTHING
    """).bindparams(id=permission_id))
    op.execute(sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.name = 'System Administrator' AND p.code = 'system.health.manage'
        ON CONFLICT DO NOTHING
    """))


def downgrade() -> None:
    raise RuntimeError("Revision 0008 is forward-only to preserve diagnostic audit history and permission state.")
