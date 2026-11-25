import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_any_permission, require_permission
from app.core.permissions import ENTITY_CREATE, ENTITY_EDIT, ENTITY_REVIEW, ENTITY_SENSITIVE_VIEW, ENTITY_VIEW, INDICATOR_REVEAL, INDICATOR_SEARCH
from app.db.session import get_db
from app.schemas.intelligence import EntityAssociationReview, EntityAssociationRoleUpdate, EntityCreate, EntityDetail, EntityLinkCreate, EntityPage, EntitySearch, EntityUpdate
from app.services import entities as svc

router = APIRouter(prefix="/entities", tags=["entities"])
_READ = require_permission(ENTITY_VIEW)


@router.get("", response_model=EntityPage)
def list_entities(
    search: str | None = Query(default=None, max_length=100),
    entity_type: Literal["Individual", "Organization", "Unknown"] | None = None,
    association_status: Literal["Suspected", "Confirmed", "Reported", "Unknown", "Cleared"] | None = None,
    page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(_READ), db: Session = Depends(get_db),
):
    return svc.list_entities(db, search=search, entity_type=entity_type, association_status=association_status,
        page=page, page_size=page_size, sensitive=ENTITY_SENSITIVE_VIEW in ctx.permissions, actor_id=ctx.user.id)


@router.post("/search", response_model=EntityPage)
def search_sensitive_entities(
    body: EntitySearch,
    page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(require_permission(ENTITY_SENSITIVE_VIEW)), db: Session = Depends(get_db),
):
    return svc.search_entities(db, body.value, sensitive=True, actor_id=ctx.user.id, page=page, page_size=page_size)


@router.post("", response_model=EntityDetail, status_code=201)
def create_entity(body: EntityCreate, ctx: AuthContext = Depends(require_permission(ENTITY_CREATE)), db: Session = Depends(get_db)):
    return svc.create_entity(db, body, ctx.user.id, sensitive=ENTITY_SENSITIVE_VIEW in ctx.permissions,
        include_indicators=INDICATOR_SEARCH in ctx.permissions, reveal_indicators=INDICATOR_REVEAL in ctx.permissions)


@router.get("/{entity_id}", response_model=EntityDetail)
def entity_detail(entity_id: uuid.UUID, ctx: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    sensitive = ENTITY_SENSITIVE_VIEW in ctx.permissions
    result = svc.get_entity(db, entity_id, sensitive=sensitive, include_indicators=INDICATOR_SEARCH in ctx.permissions,
                            reveal_indicators=INDICATOR_REVEAL in ctx.permissions)
    if sensitive:
        from app.services.audit import record_audit
        record_audit(db, user_id=ctx.user.id, action="ENTITY_SENSITIVE_VIEWED", record_type="entity", record_ref=result.entity_ref)
    if INDICATOR_REVEAL in ctx.permissions and result.associated_indicators:
        from app.services.audit import record_audit
        record_audit(db, user_id=ctx.user.id, action="ENTITY_INDICATORS_VIEWED", record_type="entity", record_ref=result.entity_ref,
            details="Viewed associated historical indicator values")
    if sensitive or (INDICATOR_REVEAL in ctx.permissions and result.associated_indicators):
        db.commit()
    return result


@router.patch("/{entity_id}", response_model=EntityDetail)
def update_entity(entity_id: uuid.UUID, body: EntityUpdate, ctx: AuthContext = Depends(require_permission(ENTITY_EDIT)), db: Session = Depends(get_db)):
    return svc.update_entity(db, entity_id, body, ctx.user.id, sensitive=ENTITY_SENSITIVE_VIEW in ctx.permissions,
        include_indicators=INDICATOR_SEARCH in ctx.permissions, reveal_indicators=INDICATOR_REVEAL in ctx.permissions)


@router.post("/{entity_id}/incidents/{incident_id}", response_model=EntityDetail, status_code=201)
def associate_incident(entity_id: uuid.UUID, incident_id: uuid.UUID, body: EntityLinkCreate,
                       ctx: AuthContext = Depends(require_permission(ENTITY_EDIT)), db: Session = Depends(get_db)):
    return svc.add_incident_association(db, entity_id, incident_id, body, ctx.user.id,
        sensitive=ENTITY_SENSITIVE_VIEW in ctx.permissions, include_indicators=INDICATOR_SEARCH in ctx.permissions,
        reveal_indicators=INDICATOR_REVEAL in ctx.permissions)


@router.patch("/{entity_id}/incidents/{incident_id}", response_model=EntityDetail)
def update_incident_role(entity_id: uuid.UUID, incident_id: uuid.UUID, body: EntityAssociationRoleUpdate,
                         ctx: AuthContext = Depends(require_permission(ENTITY_EDIT)), db: Session = Depends(get_db)):
    return svc.update_incident_role(db, entity_id, incident_id, body, ctx.user.id,
        sensitive=ENTITY_SENSITIVE_VIEW in ctx.permissions, include_indicators=INDICATOR_SEARCH in ctx.permissions,
        reveal_indicators=INDICATOR_REVEAL in ctx.permissions)


@router.patch("/{entity_id}/incidents/{incident_id}/review", response_model=EntityDetail)
def review_association(entity_id: uuid.UUID, incident_id: uuid.UUID, body: EntityAssociationReview,
                       ctx: AuthContext = Depends(require_permission(ENTITY_REVIEW)), db: Session = Depends(get_db)):
    return svc.review_association(db, entity_id, incident_id, body, ctx.user.id,
        sensitive=ENTITY_SENSITIVE_VIEW in ctx.permissions, include_indicators=INDICATOR_SEARCH in ctx.permissions,
        reveal_indicators=INDICATOR_REVEAL in ctx.permissions)
