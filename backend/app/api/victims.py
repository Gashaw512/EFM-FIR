import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_any_permission, require_permission
from app.core.permissions import (
    INCIDENT_VIEW, INDICATOR_REVEAL, INDICATOR_SEARCH,
    VICTIM_CREATE, VICTIM_EDIT, VICTIM_REVIEW, VICTIM_SEARCH, VICTIM_SENSITIVE_VIEW, VICTIM_VIEW,
)
from app.db.session import get_db
from app.schemas.intelligence import VictimCreate, VictimListItem, VictimPage, VictimReview, VictimSearch, VictimUpdate
from app.services import victims as svc

router = APIRouter(prefix="/victims", tags=["victims"])
_READ = require_permission(VICTIM_VIEW)
_PROFILE_READ = require_any_permission(VICTIM_VIEW, VICTIM_SEARCH)


@router.get("", response_model=VictimPage)
def list_victims(search: str | None = Query(default=None, max_length=100),
                 page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
                 ctx: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    return svc.list_victims(db, search=search, page=page, page_size=page_size,
                            sensitive=VICTIM_SENSITIVE_VIEW in ctx.permissions, actor_id=ctx.user.id)


@router.post("/search", response_model=VictimPage)
def search_victims(body: VictimSearch,
                   page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
                   ctx: AuthContext = Depends(require_permission(VICTIM_SEARCH)), db: Session = Depends(get_db)):
    return svc.search_victims(db, body.value, sensitive=VICTIM_SENSITIVE_VIEW in ctx.permissions,
                              actor_id=ctx.user.id, page=page, page_size=page_size)


@router.post("", response_model=VictimListItem, status_code=201)
def create_victim(body: VictimCreate, ctx: AuthContext = Depends(require_permission(VICTIM_CREATE)), db: Session = Depends(get_db)):
    if body.incident_id and INCIDENT_VIEW not in ctx.permissions:
        from fastapi import HTTPException
        raise HTTPException(403, "You may not associate a victim with an incident you cannot view")
    return svc.create_victim(db, body, ctx.user.id, sensitive=VICTIM_SENSITIVE_VIEW in ctx.permissions)


@router.get("/{victim_id}", response_model=VictimListItem)
def victim_detail(victim_id: uuid.UUID, ctx: AuthContext = Depends(_PROFILE_READ), db: Session = Depends(get_db)):
    result = svc.get_victim(db, victim_id, sensitive=VICTIM_SENSITIVE_VIEW in ctx.permissions,
        actor_id=ctx.user.id, include_indicators=INDICATOR_SEARCH in ctx.permissions,
        reveal_indicators=INDICATOR_REVEAL in ctx.permissions)
    return result


@router.patch("/{victim_id}", response_model=VictimListItem)
def update_victim(victim_id: uuid.UUID, body: VictimUpdate,
                  ctx: AuthContext = Depends(require_permission(VICTIM_EDIT)), db: Session = Depends(get_db)):
    return svc.update_victim(db, victim_id, body, ctx.user.id, sensitive=VICTIM_SENSITIVE_VIEW in ctx.permissions)


@router.patch("/{victim_id}/review", response_model=VictimListItem)
def review_victim(victim_id: uuid.UUID, body: VictimReview,
                  ctx: AuthContext = Depends(require_permission(VICTIM_REVIEW)), db: Session = Depends(get_db)):
    return svc.review_victim(db, victim_id, body, ctx.user.id, sensitive=VICTIM_SENSITIVE_VIEW in ctx.permissions)


@router.post("/{victim_id}/incidents/{incident_id}", response_model=VictimListItem, status_code=201)
def associate_incident(victim_id: uuid.UUID, incident_id: uuid.UUID,
                       ctx: AuthContext = Depends(require_any_permission(VICTIM_CREATE, VICTIM_EDIT)),
                       db: Session = Depends(get_db)):
    return svc.link_victim(db, victim_id, incident_id, ctx.user.id,
                           sensitive=VICTIM_SENSITIVE_VIEW in ctx.permissions)


@router.delete("/{victim_id}/incidents/{incident_id}", status_code=204)
def remove_incident_association(victim_id: uuid.UUID, incident_id: uuid.UUID,
                                ctx: AuthContext = Depends(require_permission(VICTIM_EDIT)),
                                db: Session = Depends(get_db)):
    svc.unlink_victim(db, victim_id, incident_id, ctx.user.id)
