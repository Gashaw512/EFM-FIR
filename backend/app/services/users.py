import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.permissions import SYSTEM_ADMINISTRATOR
from app.core.security import hash_password
from app.models import AppUser, Role, UserRole
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services.audit import record_audit


def to_out(user: AppUser) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        full_name=user.full_name,
        email=user.email,
        is_active=user.is_active,
        roles=sorted(ur.role.name for ur in user.roles),
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _load(db: Session, user_id: uuid.UUID) -> AppUser:
    stmt = select(AppUser).where(AppUser.id == user_id).options(selectinload(AppUser.roles).selectinload(UserRole.role))
    user = db.scalar(stmt.execution_options(populate_existing=True))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


def _resolve_roles(db: Session, names: list[str]) -> list[Role]:
    unique = sorted(set(names))
    roles = list(db.scalars(select(Role).where(Role.name.in_(unique))))
    missing = set(unique) - {r.name for r in roles}
    if missing:
        raise HTTPException(422, f"Unknown role(s): {', '.join(sorted(missing))}")
    return roles


def _active_admin_count(db: Session, excluding: uuid.UUID | None = None) -> int:
    stmt = (
        select(func.count(func.distinct(AppUser.id)))
        .join(UserRole, UserRole.user_id == AppUser.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.name == SYSTEM_ADMINISTRATOR, AppUser.is_active.is_(True))
    )
    if excluding is not None:
        stmt = stmt.where(AppUser.id != excluding)
    return db.scalar(stmt) or 0


def list_users(db: Session, *, search: str | None, role: str | None, is_active: bool | None, page: int, page_size: int):
    stmt = select(AppUser)
    if search:
        like = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            func.lower(AppUser.username).like(like)
            | func.lower(AppUser.full_name).like(like)
            | func.lower(func.coalesce(AppUser.email, "")).like(like)
        )
    if role:
        stmt = stmt.where(AppUser.id.in_(select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(Role.name == role)))
    if is_active is not None:
        stmt = stmt.where(AppUser.is_active.is_(is_active))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.options(selectinload(AppUser.roles).selectinload(UserRole.role))
        .order_by(AppUser.created_at.desc(), AppUser.username)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return [to_out(u) for u in rows], total


def get_user(db: Session, user_id: uuid.UUID) -> UserOut:
    return to_out(_load(db, user_id))


def create_user(db: Session, data: UserCreate, actor_id: uuid.UUID) -> UserOut:
    if db.scalar(select(AppUser.id).where(AppUser.username == data.username)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already exists")
    if data.email and db.scalar(select(AppUser.id).where(func.lower(AppUser.email) == data.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
    roles = _resolve_roles(db, data.roles)
    user = AppUser(
        username=data.username,
        full_name=data.full_name.strip(),
        email=data.email,
        password_hash=hash_password(data.password),
        is_active=data.is_active,
    )
    db.add(user)
    db.flush()
    for role in roles:
        db.add(UserRole(user_id=user.id, role_id=role.id))
    db.flush()
    record_audit(
        db, user_id=actor_id, action="USER_CREATED", record_type="user", record_ref=user.username,
        new_value={"roles": sorted(r.name for r in roles), "is_active": user.is_active},
    )
    db.commit()
    return to_out(_load(db, user.id))


def update_user(db: Session, user_id: uuid.UUID, data: UserUpdate, actor_id: uuid.UUID) -> UserOut:
    user = _load(db, user_id)
    before = {"full_name": user.full_name, "email": user.email, "is_active": user.is_active, "roles": sorted(ur.role.name for ur in user.roles)}

    if data.email is not None and data.email != user.email:
        if db.scalar(select(AppUser.id).where(func.lower(AppUser.email) == data.email, AppUser.id != user.id)):
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
        user.email = data.email
    if data.full_name is not None:
        user.full_name = data.full_name.strip()

    new_roles = None
    if data.roles is not None:
        new_roles = _resolve_roles(db, data.roles)
    will_be_active = user.is_active if data.is_active is None else data.is_active
    will_be_admin = (SYSTEM_ADMINISTRATOR in before["roles"]) if new_roles is None else any(r.name == SYSTEM_ADMINISTRATOR for r in new_roles)

    # Safety rules: an administrator cannot lock themselves out, and the last active administrator is protected.
    if user.id == actor_id and (not will_be_active or not will_be_admin):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot deactivate your own account or remove your own administrator role")
    if (SYSTEM_ADMINISTRATOR in before["roles"] and user.is_active) and (not will_be_active or not will_be_admin):
        if _active_admin_count(db, excluding=user.id) == 0:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one active System Administrator must remain")

    user.is_active = will_be_active
    if new_roles is not None:
        for ur in list(user.roles):
            db.delete(ur)
        db.flush()
        db.expire(user, ["roles"])
        for role in new_roles:
            db.add(UserRole(user_id=user.id, role_id=role.id))
    if data.password is not None:
        user.password_hash = hash_password(data.password)
    db.flush()
    db.expire(user, ["roles"])
    after = _load(db, user.id)
    record_audit(
        db, user_id=actor_id, action="USER_UPDATED", record_type="user", record_ref=user.username,
        previous_value=before,
        new_value={"full_name": after.full_name, "email": after.email, "is_active": after.is_active, "roles": sorted(ur.role.name for ur in after.roles)},
        details="Password reset by administrator" if data.password is not None else None,
    )
    db.commit()
    return to_out(_load(db, user_id))
