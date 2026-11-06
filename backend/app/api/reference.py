from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import INCIDENT_VIEW
from app.db.session import get_db
from app.models import FraudType, IncidentStatus

import uuid

router = APIRouter(prefix="/reference", tags=["reference"])


class RefItem(BaseModel):
    id: uuid.UUID
    name: str


@router.get("/fraud-types", response_model=list[RefItem])
def fraud_types(_: AuthContext = Depends(require_permission(INCIDENT_VIEW)), db: Session = Depends(get_db)):
    rows = db.execute(select(FraudType.id, FraudType.name).where(FraudType.is_active.is_(True)).order_by(FraudType.sort_order, FraudType.name))
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/statuses", response_model=list[RefItem])
def statuses(_: AuthContext = Depends(require_permission(INCIDENT_VIEW)), db: Session = Depends(get_db)):
    rows = db.execute(select(IncidentStatus.id, IncidentStatus.name).where(IncidentStatus.is_active.is_(True)).order_by(IncidentStatus.sort_order))
    return [RefItem(id=i, name=n) for i, n in rows]
