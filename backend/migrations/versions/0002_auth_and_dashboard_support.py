"""Auth and dashboard support: revoked_tokens, app_users.last_login_at, incidents.is_confirmed_fraud

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-06

Migration 0001 builds the schema from the live model metadata, so on a brand-new database it already
contains these objects when the models include them. Each step therefore checks before creating,
which keeps 0002 correct both for databases created at Phase 1 and for fresh installs.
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
    op.drop_index("ix_incidents_is_confirmed_fraud", table_name="incidents")
    op.drop_column("incidents", "is_confirmed_fraud")
    op.drop_column("app_users", "last_login_at")
    op.drop_index("ix_revoked_tokens_expires_at", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")
