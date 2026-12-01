import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import USER_MANAGE
from app.db.session import get_db
from app.schemas.user import DepartmentChoice, PermissionOut, RoleCreate, RoleOut, RoleUpdate, UserCreate, UserOut, UserPage, UserUpdate
from app.services import users as user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=UserPage)
def list_users(
    search: str | None = Query(default=None, max_length=100),
    role: str | None = None,
    is_active: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: AuthContext = Depends(require_permission(USER_MANAGE)),
    db: Session = Depends(get_db),
) -> UserPage:
    items, total = user_service.list_users(db, search=search, role=role, is_active=is_active, page=page, page_size=page_size)
    return UserPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/departments", response_model=list[DepartmentChoice])
def departments(_: AuthContext = Depends(require_permission(USER_MANAGE)), db: Session = Depends(get_db)):
    from app.services.organization import list_departments
    return list_departments(db, search=None, include_inactive=False, include_ownership=False)


@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(category: str = Query(pattern="^(EFM|DEPARTMENT)$"),
                     _: AuthContext = Depends(require_permission(USER_MANAGE))) -> list[PermissionOut]:
    return user_service.permission_catalog(category)


@router.get("/roles", response_model=list[RoleOut])
def list_roles(_: AuthContext = Depends(require_permission(USER_MANAGE)), db: Session = Depends(get_db)) -> list[RoleOut]:
    return user_service.list_roles(db)


@router.post("/roles", response_model=RoleOut, status_code=201)
def create_role(body: RoleCreate, ctx: AuthContext = Depends(require_permission(USER_MANAGE)), db: Session = Depends(get_db)) -> RoleOut:
    return user_service.create_role(db, body, ctx.user.id)


@router.patch("/roles/{role_id}", response_model=RoleOut)
def update_role(role_id: uuid.UUID, body: RoleUpdate,
                ctx: AuthContext = Depends(require_permission(USER_MANAGE)), db: Session = Depends(get_db)) -> RoleOut:
    return user_service.update_role(db, role_id, body, ctx.user.id)


@router.post("", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, ctx: AuthContext = Depends(require_permission(USER_MANAGE)), db: Session = Depends(get_db)) -> UserOut:
    return user_service.create_user(db, body, ctx.user.id)


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: uuid.UUID, _: AuthContext = Depends(require_permission(USER_MANAGE)), db: Session = Depends(get_db)) -> UserOut:
    return user_service.get_user(db, user_id)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID, body: UserUpdate, ctx: AuthContext = Depends(require_permission(USER_MANAGE)), db: Session = Depends(get_db)
) -> UserOut:
    return user_service.update_user(db, user_id, body, ctx.user.id)
