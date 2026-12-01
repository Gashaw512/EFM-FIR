"""Add private incident evidence file metadata and ownership links.

Revision ID: 0009
Revises: 0008

The historical evidence_metadata table remains unchanged. Its storage_key values
were metadata only and are not assumed to identify accessible files.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "evidence_objects",
        sa.Column("evidence_ref", sa.String(length=40), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("detected_media_type", sa.String(length=100), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=80), nullable=False),
        sa.Column("uploaded_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("scan_status", sa.String(length=24), nullable=False),
        sa.Column("lifecycle_status", sa.String(length=24), nullable=False),
        sa.Column("scan_error_code", sa.String(length=32), nullable=True),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_evidence_objects"),
        sa.CheckConstraint("file_size > 0", name="ck_evidence_objects_file_size_positive"),
        sa.CheckConstraint("scan_status IN ('scanning', 'awaiting_scan', 'clean', 'rejected', 'failed')",
                           name="ck_evidence_objects_scan_status_valid"),
        sa.CheckConstraint("lifecycle_status IN ('quarantined', 'available', 'rejected')",
                           name="ck_evidence_objects_lifecycle_status_valid"),
        sa.CheckConstraint("lifecycle_status <> 'available' OR scan_status = 'clean'",
                           name="ck_evidence_objects_available_requires_clean_scan"),
        sa.UniqueConstraint("evidence_ref", name="uq_evidence_objects_evidence_ref"),
        sa.UniqueConstraint("storage_key", name="uq_evidence_objects_storage_key"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["app_users.id"], ondelete="RESTRICT",
                                name="fk_evidence_objects_uploaded_by_id_app_users"),
    )
    op.create_table(
        "incident_evidence",
        sa.Column("incident_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("linked_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("linked_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("incident_id", "evidence_id", name="pk_incident_evidence"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="RESTRICT",
                                name="fk_incident_evidence_incident_id_incidents"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_objects.id"], ondelete="RESTRICT",
                                name="fk_incident_evidence_evidence_id_evidence_objects"),
        sa.ForeignKeyConstraint(["linked_by_id"], ["app_users.id"], ondelete="RESTRICT",
                                name="fk_incident_evidence_linked_by_id_app_users"),
        sa.UniqueConstraint("incident_id", "content_sha256", name="uq_incident_evidence_content_hash"),
        sa.CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", name="ck_incident_evidence_content_sha256_format"),
    )
    op.create_index("ix_incident_evidence_evidence_id", "incident_evidence", ["evidence_id"])

    # Evidence access is narrower than ordinary incident visibility. Oversight-only
    # administrators and read-only users receive no evidence grant. No existing role
    # receives unrelated incident or sensitive-data permissions through this revision.
    op.execute(sa.text("""
        INSERT INTO permissions (id, code, description)
        VALUES
          (gen_random_uuid(), 'incident.evidence.view', 'View metadata and download clean evidence for authorized incidents'),
          (gen_random_uuid(), 'incident.evidence.upload', 'Upload and rescan evidence for authorized incidents')
        ON CONFLICT (code) DO NOTHING
    """))
    op.execute(sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = 'incident.evidence.view'
        WHERE r.name IN ('EFM Manager', 'EFM Supervisor', 'EFM Officer')
        ON CONFLICT DO NOTHING
    """))
    op.execute(sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r JOIN permissions p ON p.code = 'incident.evidence.upload'
        WHERE r.name IN ('EFM Supervisor', 'EFM Officer')
        ON CONFLICT DO NOTHING
    """))


def downgrade() -> None:
    raise RuntimeError("Revision 0009 is forward-only to preserve evidence references and audit history.")
