import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_any_permission, require_permission
from app.core.permissions import (
    INCIDENT_CREATE,
    INCIDENT_EDIT,
    INCIDENT_OVERSIGHT_VIEW,
    INCIDENT_REVIEW,
    INCIDENT_VIEW,
)
from app.db.session import get_db
from app.schemas.incident import (
    IncidentConfirmationChange,
    IncidentCreate,
    IncidentDetail,
    IncidentPage,
    IncidentStatusChange,
    IncidentUpdate,
)
from app.services import incidents as svc

router = APIRouter(prefix="/incidents", tags=["incidents"])
_READ = require_any_permission(INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW)


@router.post("", response_model=IncidentDetail, status_code=status.HTTP_201_CREATED)
def create(
    body: IncidentCreate,
    ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.create_incident(db, body, ctx.user.id)


@router.get("", response_model=IncidentPage)
def list_incidents(
    search: str | None = Query(default=None, max_length=100),
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: uuid.UUID | None = None,
    type_id: uuid.UUID | None = None,
    severity: Literal["Low", "Medium", "High", "Critical"] | None = None,
    status_id: uuid.UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: Literal["date_detected", "incident_ref", "severity", "financial_loss", "status", "created_at"] = "date_detected",
    sort_order: Literal["asc", "desc"] = "desc",
    _: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
) -> IncidentPage:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    return svc.list_incidents(
        db,
        search=search,
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        type_id=type_id,
        severity=severity,
        status_id=status_id,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{incident_id}", response_model=IncidentDetail)
def detail(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.get_incident(db, incident_id, oversight=INCIDENT_VIEW not in ctx.permissions)


@router.patch("/{incident_id}", response_model=IncidentDetail)
def update(
    incident_id: uuid.UUID,
    body: IncidentUpdate,
    ctx: AuthContext = Depends(require_permission(INCIDENT_EDIT)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.update_incident(db, incident_id, body, ctx.user.id)


@router.post("/{incident_id}/submit", response_model=IncidentDetail)
def submit(
    incident_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.submit_incident(db, incident_id, ctx.user.id)


@router.post("/{incident_id}/status", response_model=IncidentDetail)
def change_status(
    incident_id: uuid.UUID,
    body: IncidentStatusChange,
    ctx: AuthContext = Depends(require_permission(INCIDENT_REVIEW)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.change_status(db, incident_id, body, ctx.user.id)


@router.post("/{incident_id}/confirmation", response_model=IncidentDetail)
def change_confirmation(
    incident_id: uuid.UUID,
    body: IncidentConfirmationChange,
    ctx: AuthContext = Depends(require_permission(INCIDENT_REVIEW)),
    db: Session = Depends(get_db),
) -> IncidentDetail:
    return svc.change_confirmation(db, incident_id, body, ctx.user.id)
