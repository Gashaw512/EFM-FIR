import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import or_, select, func
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import AUDIT_VIEW
from app.db.session import get_db
from app.models import AppUser, AuditLog

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditItem(BaseModel):
    id: uuid.UUID
    occurred_at: datetime
    actor: str | None
    action: str
    record_type: str
    record_ref: str | None


class AuditPage(BaseModel):
    items: list[AuditItem]
    total: int
    page: int
    page_size: int


@router.get("", response_model=AuditPage)
def list_audit(
    search: str | None = Query(default=None, max_length=100),
    record_ref: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    _: AuthContext = Depends(require_permission(AUDIT_VIEW)),
    db: Session = Depends(get_db),
) -> AuditPage:
    stmt = select(AuditLog, AppUser.full_name).outerjoin(AppUser, AppUser.id == AuditLog.user_id)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(AuditLog.action.ilike(pattern), AuditLog.record_type.ilike(pattern), AuditLog.record_ref.ilike(pattern)))
    if record_ref:
        stmt = stmt.where(AuditLog.record_ref == record_ref.strip())
    total_stmt = select(func.count(AuditLog.id))
    if search:
        pattern = f"%{search.strip()}%"
        total_stmt = total_stmt.where(or_(AuditLog.action.ilike(pattern), AuditLog.record_type.ilike(pattern), AuditLog.record_ref.ilike(pattern)))
    if record_ref:
        total_stmt = total_stmt.where(AuditLog.record_ref == record_ref.strip())
    total = db.scalar(total_stmt) or 0
    rows = db.execute(stmt.order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return AuditPage(items=[AuditItem(id=log.id, occurred_at=log.occurred_at, actor=name, action=log.action,
                                     record_type=log.record_type, record_ref=log.record_ref) for log, name in rows],
                     total=total, page=page, page_size=page_size)
