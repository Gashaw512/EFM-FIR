"""Grant the approved read-only oversight permission to System Administrator.

Revision ID: 0004
Revises: 0003
"""
import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    permissions = sa.table(
        "permissions",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("code", sa.String(100)),
        sa.column("description", sa.String(255)),
    )
    roles = sa.table("roles", sa.column("id", UUID(as_uuid=True)), sa.column("name", sa.String(64)))
    links = sa.table(
        "role_permissions",
        sa.column("role_id", UUID(as_uuid=True)),
        sa.column("permission_id", UUID(as_uuid=True)),
    )

    permission_id = bind.execute(
        sa.select(permissions.c.id).where(permissions.c.code == "incident.oversight.view")
    ).scalar_one_or_none()
    if permission_id is None:
        permission_id = uuid.uuid4()
        bind.execute(
            permissions.insert().values(
                id=permission_id,
                code="incident.oversight.view",
                description="View redacted incident and dashboard oversight summaries",
            )
        )

    role_id = bind.execute(sa.select(roles.c.id).where(roles.c.name == "System Administrator")).scalar_one_or_none()
    if role_id is not None:
        exists = bind.execute(
            sa.select(links.c.role_id).where(
                links.c.role_id == role_id,
                links.c.permission_id == permission_id,
            )
        ).first()
        if exists is None:
            bind.execute(links.insert().values(role_id=role_id, permission_id=permission_id))


def downgrade() -> None:
    bind = op.get_bind()
    permissions = sa.table(
        "permissions",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("code", sa.String(100)),
    )
    roles = sa.table("roles", sa.column("id", UUID(as_uuid=True)), sa.column("name", sa.String(64)))
    links = sa.table(
        "role_permissions",
        sa.column("role_id", UUID(as_uuid=True)),
        sa.column("permission_id", UUID(as_uuid=True)),
    )
    permission_id = bind.execute(
        sa.select(permissions.c.id).where(permissions.c.code == "incident.oversight.view")
    ).scalar_one_or_none()
    if permission_id is None:
        return
    role_id = bind.execute(sa.select(roles.c.id).where(roles.c.name == "System Administrator")).scalar_one_or_none()
    if role_id is not None:
        bind.execute(
            links.delete().where(links.c.role_id == role_id, links.c.permission_id == permission_id)
        )
    bind.execute(permissions.delete().where(permissions.c.id == permission_id))
