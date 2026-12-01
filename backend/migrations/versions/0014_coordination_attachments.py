"""Add request- and response-scoped coordination attachments.

Revision ID: 0014
Revises: 0013
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_coordination_requests_status_valid"), "coordination_requests", type_="check")
    op.create_check_constraint(op.f("ck_coordination_requests_status_valid"), "coordination_requests",
        "status IN ('Draft', 'Submitted', 'Assigned', 'In Progress', 'Response Submitted', 'Clarification Requested', 'Reviewed', 'Closed', 'Reopened', 'Withdrawn')")
    op.create_unique_constraint(
        op.f("uq_coordination_response_id_request"),
        "coordination_responses", ["id", "request_id"],
    )
    op.create_table(
        "coordination_attachments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("response_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("uploaded_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("withdrawal_reason", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(["request_id"], ["coordination_requests.id"], name=op.f("fk_coordination_attachments_request_id_coordination_requests"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["response_id", "request_id"], ["coordination_responses.id", "coordination_responses.request_id"], name=op.f("fk_coordination_attachments_response_id_coordination_responses"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_objects.id"], name=op.f("fk_coordination_attachments_evidence_id_evidence_objects"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["app_users.id"], name=op.f("fk_coordination_attachments_uploaded_by_id_app_users"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["withdrawn_by_id"], ["app_users.id"], name=op.f("fk_coordination_attachments_withdrawn_by_id_app_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_coordination_attachments")),
        sa.UniqueConstraint("evidence_id", name=op.f("uq_coordination_attachments_evidence_id")),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_coordination_attachments_sha256_format")),
        sa.CheckConstraint("(withdrawn_at IS NULL AND withdrawn_by_id IS NULL AND withdrawal_reason IS NULL) OR (withdrawn_at IS NOT NULL AND withdrawn_by_id IS NOT NULL AND withdrawal_reason IS NOT NULL)", name=op.f("ck_coordination_attachments_withdrawal_complete")),
    )
    op.create_index(op.f("ix_coordination_attachments_request_id"), "coordination_attachments", ["request_id"])
    op.create_index(op.f("ix_coordination_attachments_response_id"), "coordination_attachments", ["response_id"])
    op.create_index("uq_coordination_attachment_request_hash", "coordination_attachments", ["request_id", "sha256"], unique=True, postgresql_where=sa.text("response_id IS NULL AND withdrawn_at IS NULL"))
    op.create_index("uq_coordination_attachment_response_hash", "coordination_attachments", ["response_id", "sha256"], unique=True, postgresql_where=sa.text("response_id IS NOT NULL AND withdrawn_at IS NULL"))


def downgrade() -> None:
    raise RuntimeError("Revision 0014 is forward-only to preserve coordination evidence history.")
