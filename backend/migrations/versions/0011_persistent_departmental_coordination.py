"""Persist incident-linked departmental requests and their histories.

Revision ID: 0011
Revises: 0010
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "coordination_requests",
        sa.Column("request_ref", sa.String(40), nullable=False),
        sa.Column("incident_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(16), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("due_date", sa.Date()),
        sa.Column("requested_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("closed_by_id", postgresql.UUID(as_uuid=True)),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("closure_reason", sa.String(500)),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_coordination_requests"),
        sa.UniqueConstraint("request_ref", name="uq_coordination_requests_request_ref"),
        sa.CheckConstraint("priority IN ('Low', 'Normal', 'High', 'Urgent')", name="priority_valid"),
        sa.CheckConstraint("status IN ('Draft', 'Submitted', 'Assigned', 'In Progress', 'Response Submitted', 'Clarification Requested', 'Reviewed', 'Closed', 'Reopened')", name="status_valid"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="RESTRICT", name="fk_coordination_requests_incident_id_incidents"),
        sa.ForeignKeyConstraint(["requested_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_coordination_requests_requested_by_id_app_users"),
        sa.ForeignKeyConstraint(["closed_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_coordination_requests_closed_by_id_app_users"),
    )
    op.create_index("ix_coordination_requests_incident_id", "coordination_requests", ["incident_id"])
    op.create_index("ix_coordination_requests_requested_by_id", "coordination_requests", ["requested_by_id"])
    op.create_index("ix_coordination_requests_status_due", "coordination_requests", ["status", "due_date"])
    op.create_index("ix_coordination_requests_incident_created", "coordination_requests", ["incident_id", "created_at"])

    op.create_table(
        "coordination_assignments",
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("assigned_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True)),
        sa.Column("due_date", sa.Date()),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_coordination_assignments"),
        sa.CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="effective_window_valid"),
        sa.ForeignKeyConstraint(["request_id"], ["coordination_requests.id"], ondelete="RESTRICT", name="fk_coordination_assignments_request_id_coordination_requests"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT", name="fk_coordination_assignments_department_id_departments"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_coordination_assignments_assigned_user_id_app_users"),
        sa.ForeignKeyConstraint(["assigned_by_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_coordination_assignments_assigned_by_id_app_users"),
    )
    op.create_index("ix_coordination_assignments_request_id", "coordination_assignments", ["request_id"])
    op.create_index("ix_coordination_assignments_department_id", "coordination_assignments", ["department_id"])
    op.create_index("ix_coordination_assignments_assigned_user_id", "coordination_assignments", ["assigned_user_id"])
    op.create_index("ix_coordination_assignments_department_user", "coordination_assignments", ["department_id", "assigned_user_id", "effective_to"])
    op.create_index("uq_coordination_assignments_current", "coordination_assignments", ["request_id"], unique=True, postgresql_where=sa.text("effective_to IS NULL"))

    op.create_table(
        "coordination_responses",
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assignment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("response_text", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_coordination_responses"),
        sa.UniqueConstraint("request_id", "sequence", name="uq_coordination_response_sequence"),
        sa.ForeignKeyConstraint(["request_id"], ["coordination_requests.id"], ondelete="RESTRICT", name="fk_coordination_responses_request_id_coordination_requests"),
        sa.ForeignKeyConstraint(["assignment_id"], ["coordination_assignments.id"], ondelete="RESTRICT", name="fk_coord_response_assignment_id"),
        sa.ForeignKeyConstraint(["author_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_coordination_responses_author_id_app_users"),
    )
    op.create_index("ix_coordination_responses_request_id", "coordination_responses", ["request_id"])

    op.create_table(
        "coordination_events",
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event", sa.String(40), nullable=False),
        sa.Column("previous_status", sa.String(32)),
        sa.Column("new_status", sa.String(32)),
        sa.Column("reason", sa.String(500)),
        sa.Column("event_metadata", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_coordination_events"),
        sa.ForeignKeyConstraint(["request_id"], ["coordination_requests.id"], ondelete="RESTRICT", name="fk_coordination_events_request_id_coordination_requests"),
        sa.ForeignKeyConstraint(["actor_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_coordination_events_actor_id_app_users"),
    )
    op.create_index("ix_coordination_events_request_id", "coordination_events", ["request_id"])

    op.create_table(
        "coordination_reviews",
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("response_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_coordination_reviews"),
        sa.CheckConstraint("decision IN ('Accepted', 'Clarification Requested')", name="decision_valid"),
        sa.ForeignKeyConstraint(["request_id"], ["coordination_requests.id"], ondelete="RESTRICT", name="fk_coordination_reviews_request_id_coordination_requests"),
        sa.ForeignKeyConstraint(["response_id"], ["coordination_responses.id"], ondelete="RESTRICT", name="fk_coordination_reviews_response_id_coordination_responses"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["app_users.id"], ondelete="RESTRICT", name="fk_coordination_reviews_reviewer_id_app_users"),
    )
    op.create_index("ix_coordination_reviews_request_id", "coordination_reviews", ["request_id"])
    op.create_index("ix_coordination_reviews_response_id", "coordination_reviews", ["response_id"])
    op.create_index("ix_coordination_reviews_response_created", "coordination_reviews", ["response_id", "created_at"])

    grants = {
        "coordination.request.view": ("EFM Manager", "EFM Supervisor", "EFM Officer"),
        "coordination.request.view_all": ("EFM Manager", "EFM Supervisor"),
        "coordination.request.create": ("EFM Supervisor", "EFM Officer"),
        "coordination.request.assign": ("EFM Manager", "EFM Supervisor"),
        "coordination.request.respond": ("EFM Supervisor", "EFM Officer"),
        "coordination.request.review": ("EFM Manager", "EFM Supervisor"),
        "coordination.request.close": ("EFM Manager", "EFM Supervisor"),
    }
    descriptions = {
        "coordination.request.view": "View coordination requests created by or assigned to the user",
        "coordination.request.view_all": "View coordination requests across the EFM function",
        "coordination.request.create": "Create incident-linked departmental coordination requests",
        "coordination.request.assign": "Assign and reassign requests to departments and members",
        "coordination.request.respond": "Submit departmental responses to assigned requests",
        "coordination.request.review": "Review responses and request clarification",
        "coordination.request.close": "Close or reopen a reviewed coordination request",
    }
    for code, description in descriptions.items():
        op.execute(sa.text("INSERT INTO permissions (id, code, description) VALUES (gen_random_uuid(), :code, :description) ON CONFLICT (code) DO NOTHING").bindparams(code=code, description=description))
    for code, roles in grants.items():
        role_binds = {f"role_{index}": role for index, role in enumerate(roles)}
        role_slots = ", ".join(f":role_{index}" for index in range(len(roles)))
        op.execute(sa.text(f"""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
            WHERE r.name IN ({role_slots}) AND p.code = :code
            ON CONFLICT DO NOTHING
        """).bindparams(code=code, **role_binds))


def downgrade() -> None:
    raise RuntimeError("Revision 0011 is forward-only to preserve coordination requests and history.")
