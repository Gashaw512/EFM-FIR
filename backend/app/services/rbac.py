from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import (
    DEPARTMENT_ALLOWED_PERMISSIONS, DEPARTMENT_USER, PERMISSIONS, PROTECTED_ADMIN_PERMISSIONS,
    PROTECTED_SENSITIVE_PERMISSIONS, ROLE_CATEGORIES, ROLE_DESCRIPTIONS,
    ROLE_PERMISSIONS, SYSTEM_ADMINISTRATOR,
)
from app.models import Department, DepartmentMembership, Permission, Role, RolePermission, UserRole


def sync_rbac(db: Session) -> None:
    """Sync permission catalog and seed missing role templates without resetting configured roles."""
    db.flush()  # sessions run with autoflush off; make pending rows visible to the queries below
    perms = {p.code: p for p in db.scalars(select(Permission))}
    for code, description in PERMISSIONS.items():
        if code not in perms:
            perms[code] = Permission(code=code, description=description)
            db.add(perms[code])
    roles = {r.name: r for r in db.scalars(select(Role))}
    new_roles: set[str] = set()
    for name in ROLE_PERMISSIONS:
        if name not in roles:
            roles[name] = Role(name=name, description=ROLE_DESCRIPTIONS.get(name),
                               category=ROLE_CATEGORIES[name], is_system=True, is_active=True)
            db.add(roles[name])
            new_roles.add(name)
    db.flush()
    for name, codes in ROLE_PERMISSIONS.items():
        role = roles[name]
        # Initial role grants are inserted only once. Later app starts must not
        # overwrite administrator-approved role configuration.
        if name in new_roles:
            for code in codes:
                db.add(RolePermission(role_id=role.id, permission_id=perms[code].id))
    db.flush()


def permissions_for_user(db: Session, user_id) -> set[str]:
    category = category_for_user(db, user_id)
    if category is None:
        return set()
    stmt = (
        select(Role.category, Role.name, Role.is_system, Permission.code)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id, Role.is_active.is_(True))
    )
    rows = db.execute(stmt).all()
    permissions = {code for _, name, is_system, code in rows
        if code not in PROTECTED_ADMIN_PERMISSIONS or (is_system and name == SYSTEM_ADMINISTRATOR)}
    permissions = {code for code in permissions if code not in PROTECTED_SENSITIVE_PERMISSIONS or any(
        row_code == code and is_system for _, _, is_system, row_code in rows
    )}
    if category == DEPARTMENT_USER:
        from app.services.organization import business_today
        today = business_today()
        membership = db.scalar(select(DepartmentMembership.id)
            .join(Department, Department.id == DepartmentMembership.department_id)
            .where(DepartmentMembership.user_id == user_id,
                DepartmentMembership.is_active.is_(True),
                DepartmentMembership.effective_from <= today,
                (DepartmentMembership.effective_to.is_(None) | (DepartmentMembership.effective_to >= today)),
                Department.is_active.is_(True), Department.effective_from <= today,
                (Department.effective_to.is_(None) | (Department.effective_to >= today)))
            .limit(1))
        if membership is None:
            return set()
        return permissions & DEPARTMENT_ALLOWED_PERMISSIONS
    return permissions


def category_for_user(db: Session, user_id) -> str | None:
    stmt = (
        select(Role.category)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id, Role.is_active.is_(True))
    )
    categories = set(db.scalars(stmt))
    return next(iter(categories)) if len(categories) == 1 else None
