"""Create only fixed synthetic demo users in the guarded local demo database.

Run only after EFM_DEMO_MODE=true and the DB URL has passed the strict guard.
Never use these demo passwords in another environment.
"""
from __future__ import annotations

from sqlalchemy import func, select

from app.core.config import get_settings, require_demo_database_scope
from app.core.permissions import PERMISSIONS, ROLE_PERMISSIONS
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import AppUser, Permission, Role, RolePermission, UserRole
from app.db.base import Base
from app.services.audit import record_audit


# Migrations 0004, 0005, and 0008 can insert permission catalog entries and
# role-permission links. Those are expected authorization configuration, not
# user or fraud data. Keep the allowance narrow: roles and their catalog are
# the only tables ignored by the fresh-demo data check.
DEMO_RBAC_BASELINE_TABLES = frozenset({"roles", "permissions", "role_permissions"})


def populated_non_rbac_tables(db, tables=None) -> list[str]:
    """Return tables with rows that make an unseeded demo DB unsafe to use.

    RBAC catalog rows are approved configuration. Any user, audit, reference,
    incident, victim, entity, or other application rows still block seeding.
    """
    checked_tables = tables if tables is not None else Base.metadata.sorted_tables
    populated = []
    for table in checked_tables:
        if table.name in DEMO_RBAC_BASELINE_TABLES:
            continue
        count = db.scalar(select(func.count()).select_from(table)) or 0
        if count:
            populated.append(table.name)
    return populated


def missing_rbac_baseline(existing_permissions: set[str], existing_roles: set[str],
                          existing_links: set[tuple[str, str]]) -> tuple[set[str], set[str], set[tuple[str, str]]]:
    """Calculate only missing approved RBAC rows; never remove or rewrite rows."""
    missing_permissions = set(PERMISSIONS) - existing_permissions
    missing_roles = set(ROLE_PERMISSIONS) - existing_roles
    missing_links = {
        (role_name, code)
        for role_name, codes in ROLE_PERMISSIONS.items()
        for code in codes
        if (role_name, code) not in existing_links
    }
    return missing_permissions, missing_roles, missing_links


def ensure_demo_rbac_baseline(db) -> None:
    """Add missing catalog rows and grants without deleting existing RBAC data."""
    roles = {role.name: role for role in db.scalars(select(Role))}
    permissions = {permission.code: permission for permission in db.scalars(select(Permission))}
    links = set(db.execute(select(Role.name, Permission.code)
                           .join(RolePermission, RolePermission.role_id == Role.id)
                           .join(Permission, Permission.id == RolePermission.permission_id)).all())
    missing_permissions, missing_roles, missing_links = missing_rbac_baseline(
        set(permissions), set(roles), links
    )

    for code in sorted(missing_permissions):
        db.add(Permission(code=code, description=PERMISSIONS[code]))
    for name in sorted(missing_roles):
        db.add(Role(name=name))
    db.flush()

    roles = {role.name: role for role in db.scalars(select(Role))}
    permissions = {permission.code: permission for permission in db.scalars(select(Permission))}
    for role_name, code in sorted(missing_links):
        db.add(RolePermission(role_id=roles[role_name].id, permission_id=permissions[code].id))
    db.flush()


def seed_demo_accounts(db) -> bool:
    """Create demo accounts without modifying existing users or RBAC rows.

    Return False if both expected accounts already exist and match their fixed
    roles. Partial/mismatched state or any non-RBAC application data fails
    closed. Caller must have verified the local demo database and transaction.
    """
    existing = {name: db.scalar(select(AppUser).where(AppUser.username == name)) for name, *_ in DEMO_USERS}
    if any(existing.values()):
        if not all(existing.values()):
            raise SystemExit("Refusing partial demo-account state; inspect only the isolated local demo database.")
        for name, _full_name, _password, role_name in DEMO_USERS:
            user = existing[name]
            roles = {link.role.name for link in user.roles}
            if not user.is_active or roles != {role_name}:
                raise SystemExit("Existing demo account does not match the expected role; no changes were made.")
        return False

    populated = populated_non_rbac_tables(db)
    if populated:
        raise SystemExit("Refusing to seed a populated database. Existing rows found in: " + ", ".join(populated))

    ensure_demo_rbac_baseline(db)
    for username, full_name, password, role_name in DEMO_USERS:
        role = db.scalar(select(Role).where(Role.name == role_name))
        if role is None:
            raise RuntimeError(f"Expected existing role is not available: {role_name}")
        user = AppUser(username=username, full_name=full_name, password_hash=hash_password(password), is_active=True)
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=role.id))
        record_audit(db, user_id=None, action="LOCAL_DEMO_USER_SEEDED", record_type="user", record_ref=username,
                     details="Synthetic local demonstration account; created only in efm_fir_demo.")
    return True

DEMO_USERS = (
    ("demo.supervisor", "Synthetic Demonstration Supervisor", "LocalDemoSupervisor2026!", "EFM Supervisor"),
    ("demo.manager", "Synthetic Demonstration Manager", "LocalDemoManager2026!", "EFM Manager"),
)


def main() -> int:
    settings = get_settings()
    require_demo_database_scope(settings)
    with SessionLocal.begin() as db:
        created = seed_demo_accounts(db)
    if not created:
        print("Synthetic demo accounts already exist; no account or password was changed.")
        return 0
    print("Created the two synthetic demonstration accounts in the guarded local demo database.")
    print("Use credentials from FINAL_DEMO_SETUP_GUIDE.md; do not reuse them elsewhere.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
