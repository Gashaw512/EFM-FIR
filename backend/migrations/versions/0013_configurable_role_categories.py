"""Add role categories and configurable-role metadata.

Revision ID: 0013
Revises: 0012
"""
from alembic import op
import sqlalchemy as sa


revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("roles", sa.Column("category", sa.String(16), server_default="EFM", nullable=False))
    op.add_column("roles", sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.add_column("roles", sa.Column("is_system", sa.Boolean(), server_default=sa.false(), nullable=False))
    # op.f marks the final database name and prevents the metadata convention
    # from applying the roles prefix a second time.
    op.create_check_constraint(op.f("ck_roles_category_valid"), "roles", "category IN ('EFM', 'DEPARTMENT')")
    # Every role row that predates configurable role management is retained as
    # an existing template. In particular, existing grants are not rewritten.
    op.execute(sa.text("UPDATE roles SET category = 'EFM', is_system = true"))
    op.execute(sa.text("""
        INSERT INTO roles (id, name, description, category, is_active, is_system, created_at, updated_at)
        VALUES (gen_random_uuid(), 'Department Request Participant',
            'View and respond to requests within an active department membership.',
            'DEPARTMENT', true, true, now(), now())
        ON CONFLICT (name) DO NOTHING
    """))
    op.execute(sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM roles AS role
        JOIN permissions AS permission ON permission.code IN (
            'coordination.request.view', 'coordination.request.respond'
        )
        WHERE role.name = 'Department Request Participant'
          AND role.category = 'DEPARTMENT'
        ON CONFLICT DO NOTHING
    """))


def downgrade() -> None:
    raise RuntimeError("Revision 0013 is forward-only to preserve configurable role metadata.")
