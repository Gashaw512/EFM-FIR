import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_any_permission
from app.core.permissions import INCIDENT_OVERSIGHT_VIEW, INCIDENT_VIEW
from app.db.session import get_db
from app.schemas.dashboard import DashboardCharts, DashboardSummary, RecentIncidentPage
from app.services import dashboard as svc

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
_READ = require_any_permission(INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW)


class Filters:
    def __init__(
        self,
        start_date: date | None = None,
        end_date: date | None = None,
        fraud_type_id: uuid.UUID | None = None,
        status_id: uuid.UUID | None = None,
    ) -> None:
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=422, detail="start_date must not be after end_date")
        self.kwargs = {"start": start_date, "end": end_date, "fraud_type_id": fraud_type_id, "status_id": status_id}


@router.get("/summary", response_model=DashboardSummary)
def summary(f: Filters = Depends(), _: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    return svc.summary(db, **f.kwargs)


@router.get("/charts", response_model=DashboardCharts)
def charts(f: Filters = Depends(), _: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    return svc.charts(db, **f.kwargs)


@router.get("/recent-incidents", response_model=RecentIncidentPage)
def recent(
    f: Filters = Depends(),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    _: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
):
    return svc.recent_incidents(db, page=page, page_size=page_size, **f.kwargs)
