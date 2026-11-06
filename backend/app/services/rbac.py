from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS
from app.models import Permission, Role, RolePermission, UserRole


def sync_rbac(db: Session) -> None:
    """Make permissions and role-permission links match the catalog in app.core.permissions (idempotent)."""
    db.flush()  # sessions run with autoflush off; make pending rows visible to the queries below
    perms = {p.code: p for p in db.scalars(select(Permission))}
    for code, description in PERMISSIONS.items():
        if code not in perms:
            perms[code] = Permission(code=code, description=description)
            db.add(perms[code])
    roles = {r.name: r for r in db.scalars(select(Role))}
    for name in ROLE_PERMISSIONS:
        if name not in roles:
            roles[name] = Role(name=name)
            db.add(roles[name])
    db.flush()
    for name, codes in ROLE_PERMISSIONS.items():
        role = roles[name]
        db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
        for code in codes:
            db.add(RolePermission(role_id=role.id, permission_id=perms[code].id))
    db.flush()


def permissions_for_user(db: Session, user_id) -> set[str]:
    stmt = (
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user_id)
    )
    return set(db.scalars(stmt))
