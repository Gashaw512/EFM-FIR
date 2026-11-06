"""Bootstrap the first System Administrator. No credentials are hard-coded.

Usage (from backend/):
    python -m scripts.create_admin --username <name> --full-name "<Full Name>" [--email <addr>]

The password is read from the EFM_ADMIN_PASSWORD environment variable if set, otherwise prompted
twice without echo. The command refuses to run if an active System Administrator already exists,
unless --allow-additional is given. Run after `alembic upgrade head` and the seed script.
"""
import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.core.permissions import SYSTEM_ADMINISTRATOR
from app.core.security import hash_password, validate_password_strength
from app.db.session import SessionLocal
from app.models import AppUser, Role, UserRole
from app.services.audit import record_audit
from app.services.rbac import sync_rbac


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--username", required=True)
    ap.add_argument("--full-name", required=True)
    ap.add_argument("--email")
    ap.add_argument("--allow-additional", action="store_true", help="create another administrator even if one exists")
    args = ap.parse_args(argv)

    username = args.username.strip().lower()
    password = os.environ.get("EFM_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Administrator password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1
    try:
        validate_password_strength(password)
    except ValueError as exc:
        print(f"Invalid password: {exc}", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        sync_rbac(db)
        role = db.scalar(select(Role).where(Role.name == SYSTEM_ADMINISTRATOR))
        existing_admin = db.scalar(
            select(AppUser.id).join(UserRole, UserRole.user_id == AppUser.id)
            .where(UserRole.role_id == role.id, AppUser.is_active.is_(True)).limit(1)
        )
        if existing_admin and not args.allow_additional:
            print("An active System Administrator already exists. Use --allow-additional to create another.", file=sys.stderr)
            return 1
        if db.scalar(select(AppUser.id).where(AppUser.username == username)):
            print(f"User '{username}' already exists.", file=sys.stderr)
            return 1
        user = AppUser(username=username, full_name=args.full_name.strip(), email=(args.email or None), password_hash=hash_password(password), is_active=True)
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=role.id))
        record_audit(db, user_id=None, action="ADMIN_BOOTSTRAPPED", record_type="user", record_ref=username, details="Created via create_admin script")
        db.commit()
    print(f"System Administrator '{username}' created.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
