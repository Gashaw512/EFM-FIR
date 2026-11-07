"""Add incident severity and control gap fields.

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _incident_columns() -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns("incidents")}


def upgrade() -> None:
    # Revision 0001 creates tables from current model metadata on a fresh install.
    # Make this additive revision safe both for that path and databases at 0002.
    columns = _incident_columns()
    if "severity" not in columns:
        op.add_column("incidents", sa.Column("severity", sa.String(length=20), nullable=True))
    if "control_gap_identified" not in columns:
        op.add_column("incidents", sa.Column("control_gap_identified", sa.Text(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    columns = _incident_columns()
    if "severity" in columns and bind.execute(
        sa.text("SELECT 1 FROM incidents WHERE severity IS NOT NULL LIMIT 1")
    ).first():
        raise RuntimeError("Cannot downgrade 0003 while incident severity values exist")
    if "control_gap_identified" in columns and bind.execute(
        sa.text("SELECT 1 FROM incidents WHERE control_gap_identified IS NOT NULL LIMIT 1")
    ).first():
        raise RuntimeError("Cannot downgrade 0003 while incident control gap values exist")
    if "control_gap_identified" in columns:
        op.drop_column("incidents", "control_gap_identified")
    if "severity" in columns:
        op.drop_column("incidents", "severity")
