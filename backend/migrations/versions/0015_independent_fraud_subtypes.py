"""Allow subtypes to be maintained independently of fraud types.

Revision ID: 0015
Revises: 0014
"""
from alembic import op


revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("fraud_subtypes", "fraud_type_id", nullable=True)


def downgrade() -> None:
    # Existing independent subtypes cannot be safely assigned a parent implicitly.
    # This revision is forward-only once independent values have been created.
    raise RuntimeError("Revision 0015 is forward-only; assign parent types before any separately reviewed rollback.")
