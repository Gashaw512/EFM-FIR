import uuid
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.permissions import (
    DEPARTMENT_ALLOWED_PERMISSIONS, DEPARTMENT_USER, EFM_USER, PERMISSIONS,
    PROTECTED_ADMIN_PERMISSIONS, PROTECTED_SENSITIVE_PERMISSIONS, SYSTEM_ADMINISTRATOR,
    COORDINATION_ASSIGN, COORDINATION_CLOSE, COORDINATION_CREATE, COORDINATION_REVIEW,
    COORDINATION_RESPOND, COORDINATION_VIEW, COORDINATION_VIEW_ALL, INCIDENT_VIEW,
)
from app.core.security import hash_password
from app.models import (
    AppUser, Department, DepartmentMembership, DepartmentMembershipHistory,
    Permission, Role, RolePermission, UserRole,
)
from app.schemas.user import (
    PermissionOut, RoleCreate, RoleOut, RoleUpdate, UserCreate, UserOut, UserUpdate,
)
from app.services.audit import record_audit
from app.services.organization import business_today


def _role_category(roles: list[Role]) -> str | None:
    categories = {role.category for role in roles if role.is_active}
    return next(iter(categories)) if len(categories) == 1 else None


def to_out(user: AppUser, db: Session) -> UserOut:
    today = business_today()
    departments = db.execute(
        select(Department.id, Department.name)
        .join(DepartmentMembership, DepartmentMembership.department_id == Department.id)
        .where(
            DepartmentMembership.user_id == user.id,
            DepartmentMembership.is_active.is_(True),
            DepartmentMembership.effective_from <= today,
            (DepartmentMembership.effective_to.is_(None) | (DepartmentMembership.effective_to >= today)),
            Department.is_active.is_(True), Department.effective_from <= today,
            (Department.effective_to.is_(None) | (Department.effective_to >= today)),
        )
        .order_by(Department.name)
    ).all()
    roles = [assignment.role for assignment in user.roles]
    return UserOut(
        id=user.id, username=user.username, full_name=user.full_name, email=user.email,
        is_active=user.is_active, roles=sorted(role.name for role in roles),
        user_category=_role_category(roles), department_ids=[row.id for row in departments],
        department_names=[row.name for row in departments], created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _load(db: Session, user_id: uuid.UUID) -> AppUser:
    stmt = select(AppUser).where(AppUser.id == user_id).options(
        selectinload(AppUser.roles).selectinload(UserRole.role)
    )
    user = db.scalar(stmt.execution_options(populate_existing=True))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


def _validate_role_permissions(category: str, permission_codes: list[str], *,
                               grandfathered_sensitive: set[str] | None = None) -> list[str]:
    unique = sorted(set(permission_codes))
    if not unique:
        raise HTTPException(422, "Select at least one permission.")
    unknown = set(unique) - set(PERMISSIONS)
    if unknown:
        raise HTTPException(422, "One or more selected permissions are unavailable.")
    selected = set(unique)
    if category == DEPARTMENT_USER and not selected <= DEPARTMENT_ALLOWED_PERMISSIONS:
        raise HTTPException(422, "Department roles may only view and respond to requests in their department scope.")
    if category == EFM_USER and selected & PROTECTED_ADMIN_PERMISSIONS:
        raise HTTPException(422, "System-wide administration permissions are reserved for the protected administrator role.")
    if (selected & PROTECTED_SENSITIVE_PERMISSIONS) - (grandfathered_sensitive or set()):
        raise HTTPException(422, "Sensitive permissions already present on a legacy system role may be retained, but cannot be added through role configuration.")
    coordination_actions = {COORDINATION_ASSIGN, COORDINATION_CLOSE, COORDINATION_CREATE,
                            COORDINATION_REVIEW, COORDINATION_RESPOND, COORDINATION_VIEW_ALL}
    if category == EFM_USER and selected & coordination_actions and COORDINATION_VIEW not in selected:
        raise HTTPException(422, "Coordination actions require request viewing permission.")
    if category == EFM_USER and COORDINATION_CREATE in selected and INCIDENT_VIEW not in selected:
        raise HTTPException(422, "Creating incident-linked requests also requires incident viewing permission.")
    return unique


def _role_permissions(db: Session, role_id) -> list[str]:
    return sorted(db.scalars(
        select(Permission.code).join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id)
    ))


def role_to_out(db: Session, role: Role) -> RoleOut:
    return RoleOut(
        id=role.id, name=role.name, description=role.description,
        category=role.category, is_active=role.is_active, is_system=role.is_system,
        permissions=_role_permissions(db, role.id),
    )


def list_roles(db: Session, *, include_inactive: bool = True) -> list[RoleOut]:
    stmt = select(Role).order_by(Role.category, Role.name)
    if not include_inactive:
        stmt = stmt.where(Role.is_active.is_(True))
    return [role_to_out(db, role) for role in db.scalars(stmt)]


def permission_catalog(category: str | None = None) -> list[PermissionOut]:
    codes = set(PERMISSIONS)
    if category == DEPARTMENT_USER:
        codes &= DEPARTMENT_ALLOWED_PERMISSIONS
    elif category == EFM_USER:
        codes -= PROTECTED_ADMIN_PERMISSIONS
    return [PermissionOut(code=code, description=PERMISSIONS[code]) for code in sorted(codes)]


def _validate_permissions_in_db(db: Session, codes: list[str]) -> list[Permission]:
    rows = list(db.scalars(select(Permission).where(Permission.code.in_(codes))))
    if len(rows) != len(set(codes)):
        raise HTTPException(503, "The application permission catalogue is not synchronized.")
    return rows


def create_role(db: Session, data: RoleCreate, actor_id: uuid.UUID) -> RoleOut:
    if db.scalar(select(Role.id).where(func.lower(Role.name) == data.name.lower())):
        raise HTTPException(409, "A role with this name already exists.")
    codes = _validate_role_permissions(data.category, data.permissions)
    permission_rows = _validate_permissions_in_db(db, codes)
    role = Role(name=data.name, description=data.description or None, category=data.category,
                is_active=True, is_system=False)
    db.add(role)
    db.flush()
    for permission in permission_rows:
        db.add(RolePermission(role_id=role.id, permission_id=permission.id))
    record_audit(db, user_id=actor_id, action="ROLE_CREATED", record_type="role", record_ref=role.name,
        new_value={"category": role.category, "permissions": codes, "is_active": role.is_active})
    db.commit()
    return role_to_out(db, role)


def _active_admin_count(db: Session, excluding: uuid.UUID | None = None) -> int:
    stmt = (
        select(func.count(func.distinct(AppUser.id)))
        .join(UserRole, UserRole.user_id == AppUser.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.name == SYSTEM_ADMINISTRATOR, Role.is_active.is_(True), AppUser.is_active.is_(True))
    )
    if excluding is not None:
        stmt = stmt.where(AppUser.id != excluding)
    return db.scalar(stmt) or 0


def _is_system_admin(db: Session, user_id: uuid.UUID) -> bool:
    return db.scalar(select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(
        UserRole.user_id == user_id, Role.name == SYSTEM_ADMINISTRATOR, Role.is_active.is_(True)
    ).limit(1)) is not None


def update_role(db: Session, role_id: uuid.UUID, data: RoleUpdate, actor_id: uuid.UUID) -> RoleOut:
    role = db.scalar(select(Role).where(Role.id == role_id).with_for_update())
    if role is None:
        raise HTTPException(404, "Role not found")
    if role.name == SYSTEM_ADMINISTRATOR:
        raise HTTPException(422, "The protected System Administrator role cannot be modified or deactivated.")
    if db.scalar(select(UserRole.user_id).where(UserRole.role_id == role.id, UserRole.user_id == actor_id).limit(1)):
        raise HTTPException(403, "You cannot modify a role assigned to your own account.")

    changes = data.model_dump(exclude_unset=True, exclude={"reason"})
    before = {"description": role.description, "permissions": _role_permissions(db, role.id), "is_active": role.is_active}
    if changes.get("is_active") is False:
        assigned = db.scalar(select(UserRole.user_id).where(UserRole.role_id == role.id).limit(1))
        if assigned is not None:
            raise HTTPException(409, "Reassign all users before deactivating this role.")
    if "permissions" in changes and changes["permissions"] is not None:
        prior_codes = set(before["permissions"])
        codes = _validate_role_permissions(role.category, changes["permissions"],
            grandfathered_sensitive=prior_codes & PROTECTED_SENSITIVE_PERMISSIONS if role.is_system else set())
        permission_rows = _validate_permissions_in_db(db, codes)
        for assignment in list(db.scalars(select(RolePermission).where(RolePermission.role_id == role.id))):
            db.delete(assignment)
        db.flush()
        for permission in permission_rows:
            db.add(RolePermission(role_id=role.id, permission_id=permission.id))
    for key, value in changes.items():
        if key != "permissions":
            setattr(role, key, value)
    db.flush()
    after = {"description": role.description, "permissions": _role_permissions(db, role.id), "is_active": role.is_active}
    record_audit(db, user_id=actor_id, action="ROLE_UPDATED", record_type="role", record_ref=role.name,
        previous_value=before, new_value=after, details=data.reason)
    db.commit()
    return role_to_out(db, role)


def _resolve_roles(db: Session, names: list[str], category: str) -> list[Role]:
    unique = sorted(set(names))
    if len(unique) != len(names):
        raise HTTPException(422, "Duplicate role assignments are not allowed.")
    roles = list(db.scalars(select(Role).where(Role.name.in_(unique), Role.is_active.is_(True)).with_for_update()))
    missing = set(unique) - {role.name for role in roles}
    if missing:
        raise HTTPException(422, "One or more selected roles are unavailable or inactive.")
    if not roles or any(role.category != category for role in roles):
        raise HTTPException(422, "Selected roles must all match the chosen user category.")
    for role in roles:
        codes = _role_permissions(db, role.id)
        # Fail closed if legacy/manual permission edits violate the category policy.
        if not role.is_system:
            _validate_role_permissions(role.category, codes)
    return roles


def _current_memberships(db: Session, user_id: uuid.UUID) -> list[DepartmentMembership]:
    today = business_today()
    return list(db.scalars(select(DepartmentMembership).join(Department, Department.id == DepartmentMembership.department_id).where(
        DepartmentMembership.user_id == user_id,
        DepartmentMembership.is_active.is_(True),
        DepartmentMembership.effective_from <= today,
        (DepartmentMembership.effective_to.is_(None) | (DepartmentMembership.effective_to >= today)),
        Department.is_active.is_(True), Department.effective_from <= today,
        (Department.effective_to.is_(None) | (Department.effective_to >= today)),
    )))


def _add_membership(db: Session, department_id: uuid.UUID, user: AppUser, actor_id: uuid.UUID,
                    *, reason: str) -> None:
    today = business_today()
    department = db.get(Department, department_id)
    if department is None or not department.is_active or department.effective_from > today or (
        department.effective_to is not None and department.effective_to < today
    ):
        raise HTTPException(422, "Select an active department.")
    existing = db.scalar(select(DepartmentMembership.id).where(
        DepartmentMembership.department_id == department_id,
        DepartmentMembership.user_id == user.id,
        DepartmentMembership.is_active.is_(True),
        DepartmentMembership.effective_from <= today,
        (DepartmentMembership.effective_to.is_(None) | (DepartmentMembership.effective_to >= today)),
    ).limit(1))
    if existing:
        return
    membership = DepartmentMembership(department_id=department.id, user_id=user.id, effective_from=today,
        is_active=True, created_by_id=actor_id, updated_by_id=actor_id)
    db.add(membership)
    db.flush()
    db.add(DepartmentMembershipHistory(department_id=department.id, user_id=user.id, membership_id=membership.id,
        action="ADDED", reason=reason, previous_value=None,
        new_value={"effective_from": today.isoformat(), "is_active": True}, actor_id=actor_id))
    record_audit(db, user_id=actor_id, action="DEPARTMENT_MEMBERSHIP_ADDED", record_type="department_membership",
        record_ref=str(membership.id), new_value={"department_code": department.code, "user_id": str(user.id),
        "effective_from": today.isoformat()}, details=reason)


def _validate_category_department(db: Session, category: str, department_id, memberships: list[DepartmentMembership], *, required: bool) -> None:
    if category == EFM_USER:
        if department_id is not None:
            raise HTTPException(422, "Only Department Users can be assigned a department during account setup.")
        return
    if category != DEPARTMENT_USER:
        raise HTTPException(422, "Select a valid user category.")
    if department_id is None and required and not memberships:
        raise HTTPException(422, "A Department User must belong to at least one active department.")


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
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return [to_out(user, db) for user in rows], total


def get_user(db: Session, user_id: uuid.UUID) -> UserOut:
    return to_out(_load(db, user_id), db)


def create_user(db: Session, data: UserCreate, actor_id: uuid.UUID) -> UserOut:
    if db.scalar(select(AppUser.id).where(AppUser.username == data.username)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already exists")
    if data.email and db.scalar(select(AppUser.id).where(func.lower(AppUser.email) == data.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
    roles = _resolve_roles(db, data.roles, data.user_category)
    if any(role.name == SYSTEM_ADMINISTRATOR for role in roles) and not _is_system_admin(db, actor_id):
        raise HTTPException(403, "Only a System Administrator can assign the protected administrator role.")
    if data.user_category == DEPARTMENT_USER:
        if data.department_id is None:
            raise HTTPException(422, "Select a department for this Department User.")
        department = db.get(Department, data.department_id)
        today = business_today()
        if department is None or not department.is_active or department.effective_from > today or (
            department.effective_to is not None and department.effective_to < today
        ):
            raise HTTPException(422, "Select an active department.")
    elif data.department_id is not None:
        raise HTTPException(422, "Only Department Users can be assigned a department during account setup.")

    user = AppUser(username=data.username, full_name=data.full_name.strip(), email=data.email,
        password_hash=hash_password(data.password), is_active=data.is_active)
    db.add(user)
    db.flush()
    for role in roles:
        db.add(UserRole(user_id=user.id, role_id=role.id))
    if data.user_category == DEPARTMENT_USER and data.department_id:
        _add_membership(db, data.department_id, user, actor_id, reason="Department membership established during account creation")
    db.flush()
    record_audit(db, user_id=actor_id, action="USER_CREATED", record_type="user", record_ref=user.username,
        new_value={"roles": sorted(role.name for role in roles), "user_category": data.user_category,
                   "department_id": str(data.department_id) if data.department_id else None, "is_active": user.is_active})
    db.commit()
    return to_out(_load(db, user.id), db)


def update_user(db: Session, user_id: uuid.UUID, data: UserUpdate, actor_id: uuid.UUID) -> UserOut:
    user = _load(db, user_id)
    before_roles = sorted(assignment.role.name for assignment in user.roles)
    before_category = _role_category([assignment.role for assignment in user.roles])
    before = {"full_name": user.full_name, "email": user.email, "is_active": user.is_active, "roles": before_roles,
              "user_category": before_category}
    if data.email is not None and data.email != user.email:
        if db.scalar(select(AppUser.id).where(func.lower(AppUser.email) == data.email, AppUser.id != user.id)):
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
        user.email = data.email
    if data.full_name is not None:
        user.full_name = data.full_name.strip()

    new_roles = None
    if data.roles is not None:
        requested_category = data.user_category or before_category
        if requested_category is None:
            raise HTTPException(409, "This account has inconsistent role categories. Correct its role assignments before editing it.")
        new_roles = _resolve_roles(db, data.roles, requested_category)
    category = data.user_category or (_role_category(new_roles) if new_roles is not None else before_category)
    if category is None:
        raise HTTPException(409, "This account has no single effective user category.")
    effective_roles = new_roles if new_roles is not None else [assignment.role for assignment in user.roles]
    if category != _role_category(effective_roles):
        raise HTTPException(422, "The chosen roles do not match the selected user category.")
    roles_changed = new_roles is not None and sorted(role.name for role in new_roles) != before_roles
    category_changed = category != before_category
    membership_rows = _current_memberships(db, user.id)
    _validate_category_department(db, category, data.department_id, membership_rows,
                                  required=(category == DEPARTMENT_USER and not membership_rows))
    membership_change = data.department_id is not None and all(row.department_id != data.department_id for row in membership_rows)
    if (roles_changed or category_changed or membership_change) and not data.reason:
        raise HTTPException(422, "Enter a reason for changing role, category, or department access.")
    if user.id == actor_id and (roles_changed or category_changed or membership_change or data.is_active is False):
        raise HTTPException(400, "You cannot change your own role, category, department access, or account status.")

    will_be_active = user.is_active if data.is_active is None else data.is_active
    assigned_roles = effective_roles
    will_be_admin = any(role.name == SYSTEM_ADMINISTRATOR and role.is_active for role in assigned_roles)
    if SYSTEM_ADMINISTRATOR in before_roles or will_be_admin:
        # Serialize concurrent admin removal/disable operations before counting.
        db.scalar(select(Role.id).where(Role.name == SYSTEM_ADMINISTRATOR).with_for_update())
    if (SYSTEM_ADMINISTRATOR in before_roles and user.is_active) and (not will_be_active or not will_be_admin):
        if _active_admin_count(db, excluding=user.id) == 0:
            raise HTTPException(400, "At least one active System Administrator must remain.")
    if any(role.name == SYSTEM_ADMINISTRATOR for role in assigned_roles) and not _is_system_admin(db, actor_id):
        raise HTTPException(403, "Only a System Administrator can assign the protected administrator role.")

    if data.department_id is not None:
        _add_membership(db, data.department_id, user, actor_id, reason=data.reason or "Department membership updated by administrator")
    user.is_active = will_be_active
    if new_roles is not None:
        for assignment in list(user.roles):
            db.delete(assignment)
        db.flush()
        db.expire(user, ["roles"])
        for role in new_roles:
            db.add(UserRole(user_id=user.id, role_id=role.id))
    if data.password is not None:
        user.password_hash = hash_password(data.password)
    db.flush()
    updated = _load(db, user.id)
    after = {"full_name": updated.full_name, "email": updated.email, "is_active": updated.is_active,
             "roles": sorted(assignment.role.name for assignment in updated.roles),
             "user_category": _role_category([assignment.role for assignment in updated.roles])}
    if roles_changed or category_changed:
        record_audit(db, user_id=actor_id, action="USER_ROLES_CHANGED", record_type="user", record_ref=user.username,
            previous_value={"roles": before_roles, "user_category": before_category},
            new_value={"roles": after["roles"], "user_category": after["user_category"]}, details=data.reason)
    record_audit(db, user_id=actor_id, action="USER_UPDATED", record_type="user", record_ref=user.username,
        previous_value=before, new_value=after,
        details=data.reason if (roles_changed or category_changed or membership_change) else (
            "Password reset by administrator" if data.password is not None else None))
    db.commit()
    return to_out(_load(db, user_id), db)
