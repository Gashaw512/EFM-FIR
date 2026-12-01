from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.permissions import SYSTEM_HEALTH_MANAGE
from app.db.session import get_db
from app.models import NotificationDelivery, NotificationEvent
from app.services.notifications import NotificationValidationError, retry_delivery

router = APIRouter(prefix="/notifications", tags=["notifications"])


class DeliveryItem(BaseModel):
    id: uuid.UUID
    event_type: str
    event_reference: str | None
    recipient_email: str
    template_key: str
    status: str
    attempt_count: int
    max_attempts: int
    retryable: bool
    next_retry_at: datetime | None
    last_attempt_at: datetime | None
    sent_at: datetime | None
    failure_reason: str | None
    created_at: datetime


class DeliveryPage(BaseModel):
    items: list[DeliveryItem]
    total: int
    page: int
    page_size: int


@router.get("/deliveries", response_model=DeliveryPage)
def list_deliveries(
    status: str | None = Query(default=None, pattern="^(pending|processing|sent|failed|skipped)$"),
    page: int = Query(default=1, ge=1), page_size: int = Query(default=50, ge=1, le=100),
    _: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db),
) -> DeliveryPage:
    stmt = select(NotificationDelivery, NotificationEvent.event_type, NotificationEvent.event_reference).join(
        NotificationEvent, NotificationEvent.id == NotificationDelivery.event_id)
    count_stmt = select(func.count(NotificationDelivery.id))
    if status:
        stmt = stmt.where(NotificationDelivery.status == status)
        count_stmt = count_stmt.where(NotificationDelivery.status == status)
    rows = db.execute(stmt.order_by(NotificationDelivery.created_at.desc(), NotificationDelivery.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    items = [DeliveryItem(id=d.id, event_type=event_type, event_reference=event_ref, recipient_email=d.recipient_email,
        template_key=d.template_key, status=d.status, attempt_count=d.attempt_count, max_attempts=d.max_attempts,
        retryable=d.retryable, next_retry_at=d.next_retry_at, last_attempt_at=d.last_attempt_at, sent_at=d.sent_at,
        failure_reason=d.failure_reason, created_at=d.created_at) for d, event_type, event_ref in rows]
    return DeliveryPage(items=items, total=db.scalar(count_stmt) or 0, page=page, page_size=page_size)


@router.post("/deliveries/{delivery_id}/retry", response_model=DeliveryItem)
def retry_failed_delivery(delivery_id: uuid.UUID, ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)) -> DeliveryItem:
    try:
        delivery = retry_delivery(db, delivery_id, actor_id=ctx.user.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except NotificationValidationError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    event = db.get(NotificationEvent, delivery.event_id)
    db.commit()
    return DeliveryItem(id=delivery.id, event_type=event.event_type if event else "unknown",
        event_reference=event.event_reference if event else None, recipient_email=delivery.recipient_email,
        template_key=delivery.template_key, status=delivery.status, attempt_count=delivery.attempt_count,
        max_attempts=delivery.max_attempts, retryable=delivery.retryable, next_retry_at=delivery.next_retry_at,
        last_attempt_at=delivery.last_attempt_at, sent_at=delivery.sent_at, failure_reason=delivery.failure_reason,
        created_at=delivery.created_at)
