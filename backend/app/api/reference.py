from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_any_permission
from app.core.permissions import INCIDENT_OVERSIGHT_VIEW, INCIDENT_VIEW
from app.db.session import get_db
from app.models import FraudSubtype, FraudType, IncidentStatus
from app.services.incidents import available_channels

import uuid

router = APIRouter(prefix="/reference", tags=["reference"])
_READ = require_any_permission(INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW)


class RefItem(BaseModel):
    id: uuid.UUID
    name: str


@router.get("/fraud-types", response_model=list[RefItem])
def fraud_types(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    rows = db.execute(select(FraudType.id, FraudType.name).where(FraudType.is_active.is_(True)).order_by(FraudType.sort_order, FraudType.name))
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/statuses", response_model=list[RefItem])
def statuses(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    rows = db.execute(select(IncidentStatus.id, IncidentStatus.name).where(IncidentStatus.is_active.is_(True)).order_by(IncidentStatus.sort_order))
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/fraud-subtypes", response_model=list[RefItem])
def fraud_subtypes(
    fraud_type_id: uuid.UUID,
    _: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(FraudSubtype.id, FraudSubtype.name)
        .where(FraudSubtype.fraud_type_id == fraud_type_id, FraudSubtype.is_active.is_(True))
        .order_by(FraudSubtype.name)
    )
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/channels", response_model=list[str])
def channels(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    return available_channels(db)
