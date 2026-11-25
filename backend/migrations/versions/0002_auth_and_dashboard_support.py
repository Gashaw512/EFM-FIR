"""Compatibility guard for initial authentication and dashboard schema objects.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-06

The frozen 0001 baseline from the original revision already contains these objects. Keep
the guarded checks for databases initialized by older partial schemas; on a fresh canonical
install this compatibility revision is intentionally a no-op.
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _columns(inspector, table):
    return {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if "revoked_tokens" not in insp.get_table_names():
        op.create_table(
            "revoked_tokens",
            sa.Column("jti", sa.String(64), primary_key=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_revoked_tokens_expires_at", "revoked_tokens", ["expires_at"])

    if "last_login_at" not in _columns(insp, "app_users"):
        op.add_column("app_users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))

    if "is_confirmed_fraud" not in _columns(insp, "incidents"):
        op.add_column(
            "incidents",
            sa.Column("is_confirmed_fraud", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        )
        op.create_index("ix_incidents_is_confirmed_fraud", "incidents", ["is_confirmed_fraud"])


def downgrade() -> None:
    # These objects are part of the canonical 0001 baseline. Removing them here would
    # make a database at revision 0001 inconsistent with that baseline.
    pass
