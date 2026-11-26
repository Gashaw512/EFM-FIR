from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import SYSTEM_HEALTH_MANAGE
from app.db.session import get_db
from app.schemas.system_health import SystemHealthHistory, SystemHealthLogPage, SystemHealthRunResult
from app.services import system_health

router = APIRouter(prefix="/admin/system-health", tags=["system-health"])


@router.get("")
def get_latest_health_report(
    _ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)),
    db: Session = Depends(get_db),
):
    return system_health.latest(db)


@router.post("/run", response_model=SystemHealthRunResult)
def run_full_system_health_check(
    ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)),
    db: Session = Depends(get_db),
):
    return system_health.run_health_check(db, ctx.user.id, ctx.user.full_name)


@router.get("/history", response_model=SystemHealthHistory)
def get_system_health_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    _ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)),
    db: Session = Depends(get_db),
):
    return system_health.history(db, page, page_size)


@router.get("/logs", response_model=SystemHealthLogPage)
def get_system_health_logs(
    source: Literal["backend", "nginx_error", "nginx_access", "postgresql"] | None = None,
    level: Literal["error", "warning", "info"] | None = None,
    since_minutes: int | None = Query(default=None, ge=1, le=43200),
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)),
    db: Session = Depends(get_db),
):
    return system_health.logs(db, source=source, level=level, since_minutes=since_minutes,
                              limit=limit, actor_id=ctx.user.id)
