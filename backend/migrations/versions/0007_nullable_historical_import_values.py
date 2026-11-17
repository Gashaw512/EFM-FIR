"""Allow source-missing values on imported historical incidents.

Revision ID: 0007
Revises: 0006

This is a forward-only compatibility change. It relaxes required columns so an
incomplete source row can be retained as such; it does not backfill records.
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("incidents", "incident_date", existing_type=sa.Date(), nullable=True)
    op.alter_column("incidents", "fraud_type_id", existing_type=sa.Uuid(), nullable=True)
    op.alter_column("incidents", "status_id", existing_type=sa.Uuid(), nullable=True)
    op.alter_column("incidents", "brief_description", existing_type=sa.String(length=500), nullable=True)

    for column in ("currency", "attempted_amount", "successful_amount", "total_exposure", "actual_loss", "recovered_amount"):
        column_type = sa.String(length=3) if column == "currency" else sa.Numeric(precision=18, scale=2)
        op.alter_column("financial_impacts", column, existing_type=column_type, nullable=True)


def downgrade() -> None:
    raise RuntimeError("Revision 0007 is forward-only; imported historical records may contain legitimate NULL values.")
