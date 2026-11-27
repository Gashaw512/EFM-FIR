"""Create only fixed synthetic demo users in the guarded local demo database.

Run only after EFM_DEMO_MODE=true and the DB URL has passed the strict guard.
Never use these demo passwords in another environment.
"""
from __future__ import annotations

from sqlalchemy import func, select

from app.core.config import get_settings, validate_demo_database_scope
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import AppUser, Role, UserRole
from app.db.base import Base
from app.services.audit import record_audit
from app.services.rbac import sync_rbac

DEMO_USERS = (
    ("demo.supervisor", "Synthetic Demonstration Supervisor", "LocalDemoSupervisor2026!", "EFM Supervisor"),
    ("demo.manager", "Synthetic Demonstration Manager", "LocalDemoManager2026!", "EFM Manager"),
)


def main() -> int:
    settings = get_settings()
    validate_demo_database_scope(settings)
    if not settings.efm_demo_mode:
        raise SystemExit("Refusing to seed demo accounts: EFM_DEMO_MODE is not true.")
    with SessionLocal.begin() as db:
        existing = {name: db.scalar(select(AppUser).where(AppUser.username == name)) for name, *_ in DEMO_USERS}
        if any(existing.values()):
            if not all(existing.values()):
                raise SystemExit("Refusing partial demo-account state; inspect only the isolated local demo database.")
            for name, _full_name, _password, role_name in DEMO_USERS:
                user = existing[name]
                roles = {link.role.name for link in user.roles}
                if not user.is_active or roles != {role_name}:
                    raise SystemExit("Existing demo account does not match the expected role; no changes were made.")
            print("Synthetic demo accounts already exist; no account or password was changed.")
            return 0

        populated = []
        for table in Base.metadata.sorted_tables:
            count = db.scalar(select(func.count()).select_from(table)) or 0
            if count:
                populated.append(table.name)
        if populated:
            raise SystemExit("Refusing to seed a populated database. Existing rows found in: " + ", ".join(populated))

        sync_rbac(db)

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
    print("Created the two synthetic demonstration accounts in the guarded local demo database.")
    print("Use credentials from FINAL_DEMO_SETUP_GUIDE.md; do not reuse them elsewhere.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
