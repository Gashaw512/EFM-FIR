import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import ENTITY_EDIT, ENTITY_VIEW, INDICATOR_CREATE, INDICATOR_REVEAL, INDICATOR_SEARCH, VICTIM_CREATE, VICTIM_EDIT
from app.core.permissions import VICTIM_SEARCH, VICTIM_VIEW
from app.db.session import get_db
from app.schemas.intelligence import IndicatorCreate, IndicatorSearch, IndicatorSearchResult
from app.services import indicators as svc

router = APIRouter(prefix="/indicators", tags=["historical indicators"])


@router.post("", status_code=201)
def create_indicator(body: IndicatorCreate, ctx: AuthContext = Depends(require_permission(INDICATOR_CREATE)),
                     db: Session = Depends(get_db)):
    if body.entity_ids and ENTITY_EDIT not in ctx.permissions:
        from fastapi import HTTPException
        raise HTTPException(403, "You may not associate indicators with entity profiles")
    if body.victim_ids and not ctx.permissions.intersection({VICTIM_CREATE, VICTIM_EDIT}):
        from fastapi import HTTPException
        raise HTTPException(403, "You may not associate indicators with victim profiles")
    indicator = svc.create_indicator(db, body, ctx.user.id)
    return {"id": indicator.id, "indicator_type": indicator.indicator_type,
            "linked": True}


@router.post("/{indicator_id}/entities/{entity_id}", status_code=201)
def associate_indicator_with_entity(indicator_id: uuid.UUID, entity_id: uuid.UUID,
                                    ctx: AuthContext = Depends(require_permission(INDICATOR_CREATE)),
                                    db: Session = Depends(get_db)):
    if ENTITY_EDIT not in ctx.permissions:
        from fastapi import HTTPException
        raise HTTPException(403, "You may not associate indicators with entity profiles")
    svc.link_entity_indicator(db, indicator_id, entity_id, ctx.user.id)
    return {"linked": True}


@router.post("/search", response_model=IndicatorSearchResult)
def search_indicator(body: IndicatorSearch,
                     ctx: AuthContext = Depends(require_permission(INDICATOR_SEARCH)),
                     db: Session = Depends(get_db)):
    return svc.search_indicator(db, body.indicator_type, body.value,
                                reveal=INDICATOR_REVEAL in ctx.permissions,
                                include_entities=ENTITY_VIEW in ctx.permissions,
                                include_victims=bool(ctx.permissions.intersection({VICTIM_VIEW, VICTIM_SEARCH})),
                                actor_id=ctx.user.id)


@router.get("/{indicator_id}", response_model=IndicatorSearchResult)
def indicator_detail(indicator_id: uuid.UUID,
                     ctx: AuthContext = Depends(require_permission(INDICATOR_SEARCH)),
                     db: Session = Depends(get_db)):
    return svc.get_indicator(db, indicator_id,
        reveal=INDICATOR_REVEAL in ctx.permissions,
        include_entities=ENTITY_VIEW in ctx.permissions,
        include_victims=bool(ctx.permissions.intersection({VICTIM_VIEW, VICTIM_SEARCH})),
        actor_id=ctx.user.id)
