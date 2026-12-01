"""Persistent, bounded email outbox. Business services own recipient resolution."""
from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AppUser, NotificationDelivery, NotificationEvent
from app.services import email_delivery
from app.services.audit import record_audit

LOGGER = logging.getLogger(__name__)
EVENT_TYPES = frozenset({
    "account.created", "account.activated", "account.deactivated", "account.role_changed",
    "incident.assigned", "incident.reassigned", "incident.status_changed", "incident.review_requested", "incident.review_completed",
    "coordination.request_assigned", "coordination.new_request", "coordination.new_response",
    "coordination.clarification_requested", "coordination.request_withdrawn", "coordination.request_completed",
    "coordination.due_soon", "coordination.overdue",
})
_EVENT_LABELS = {value: value.replace(".", " - ").replace("_", " ").capitalize() for value in EVENT_TYPES}
_CONTEXT_FIELDS = frozenset({"recipient_name", "application_name", "incident_reference", "request_reference", "department_name", "assigned_officer", "request_due_date", "event_date", "action_url"})
_REFERENCE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")


class NotificationValidationError(ValueError):
    pass


def utcnow() -> datetime:
    return datetime.now(UTC)


def validate_context(context: dict[str, Any]) -> dict[str, str]:
    if not isinstance(context, dict) or set(context) - _CONTEXT_FIELDS:
        raise NotificationValidationError("Notification context contains unsupported fields.")
    clean: dict[str, str] = {}
    for key, value in context.items():
        if not isinstance(value, str) or len(value) > 240 or any(ord(char) < 32 and char not in "\t" for char in value):
            raise NotificationValidationError("Notification context values must be short plain text.")
        if key in {"incident_reference", "request_reference"} and value and not _REFERENCE.fullmatch(value):
            raise NotificationValidationError("A business reference has an invalid format.")
        if key == "action_url" and value and (not value.startswith("/") or value.startswith("//") or "\\" in value or "\r" in value or "\n" in value):
            raise NotificationValidationError("Notification links must be relative application paths.")
        clean[key] = value
    return clean


RecipientResolver = Callable[[Session, str | None], Sequence[uuid.UUID]]


def enqueue_notification(
    db: Session,
    *,
    event_type: str,
    event_reference: str | None,
    idempotency_key: str,
    recipient_resolver: RecipientResolver,
    triggered_by_id: uuid.UUID | None = None,
    safe_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Enqueue in the caller's transaction; resolver must enforce business recipient policy.

    This function deliberately accepts a trusted resolver, not frontend email addresses. The
    resolver must select users from the event's authorized business relationships.
    """
    if event_type not in EVENT_TYPES:
        raise NotificationValidationError("Notification event type is not supported.")
    if not idempotency_key or len(idempotency_key) > 128 or any(ord(char) < 33 for char in idempotency_key):
        raise NotificationValidationError("Notification idempotency key is invalid.")
    if event_reference and not _REFERENCE.fullmatch(event_reference):
        raise NotificationValidationError("Notification reference is invalid.")
    context = validate_context(safe_context or {})
    event_id = db.execute(pg_insert(NotificationEvent).values(
        event_type=event_type, event_reference=event_reference, idempotency_key=idempotency_key,
        triggered_by_id=triggered_by_id, status="pending", safe_context=context,
    ).on_conflict_do_nothing(index_elements=["idempotency_key"]).returning(NotificationEvent.id)).scalar_one_or_none()
    if event_id is None:
        event = db.scalar(select(NotificationEvent).where(NotificationEvent.idempotency_key == idempotency_key))
        if event is None:
            raise RuntimeError("The notification event could not be loaded after idempotency check.")
        return {"event_id": event.id, "created": False, "deliveries_created": 0}

    resolved_ids = list(dict.fromkeys(recipient_resolver(db, event_reference)))
    if not all(isinstance(user_id, uuid.UUID) for user_id in resolved_ids):
        raise NotificationValidationError("Recipient resolver returned an invalid user identity.")
    recipients = db.scalars(select(AppUser).where(AppUser.id.in_(resolved_ids), AppUser.is_active.is_(True), AppUser.email.is_not(None))).all() if resolved_ids else []
    record_audit(db, user_id=triggered_by_id, action="NOTIFICATION_EVENT_QUEUED", record_type="notification_event",
                 record_ref=str(event_id), new_value={"event_type": event_type}, details="A notification event was added to the delivery queue.")

    settings = get_settings()
    deliveries = 0
    for recipient in recipients:
        result = db.execute(pg_insert(NotificationDelivery).values(
            event_id=event_id, recipient_user_id=recipient.id, recipient_email=recipient.email.strip().casefold(),
            template_key=f"{event_type}.v1", template_version=1, status="pending", attempt_count=0,
            max_attempts=settings.notification_max_attempts, retryable=True,
        ).on_conflict_do_nothing(index_elements=["event_id", "recipient_email"]))
        deliveries += max(result.rowcount or 0, 0)
    db.flush()
    if deliveries == 0:
        event = db.get(NotificationEvent, event_id)
        if event:
            event.status = "failed"
            event.processed_at = utcnow()
        record_audit(db, user_id=None, action="NOTIFICATION_EVENT_NO_RECIPIENT", record_type="notification_event",
                     record_ref=str(event_id), details="No active, deliverable recipient could be resolved; no email was sent.")
    return {"event_id": event_id, "created": True, "deliveries_created": deliveries}


def _render(event: NotificationEvent) -> tuple[str, str]:
    context = event.safe_context
    subject = f"EFM-FIR: {_EVENT_LABELS[event.event_type]}"
    body_lines = [f"{context.get('application_name', 'EFM-FIR')} notification", "", f"Event: {_EVENT_LABELS[event.event_type]}"]
    labels = {"incident_reference": "Incident reference", "request_reference": "Request reference", "department_name": "Department", "assigned_officer": "Assigned officer", "request_due_date": "Due date", "event_date": "Event date"}
    body_lines.extend(f"{labels[key]}: {context[key]}" for key in labels if context.get(key))
    if context.get("action_url"):
        body_lines.extend(["", "Open EFM-FIR:", context["action_url"]])
    body_lines.extend(["", "Sign in to EFM-FIR to review this notification."])
    return subject, "\n".join(body_lines)


def _ready(db: Session) -> bool:
    config = email_delivery.load_config(db)
    try:
        email_delivery._validate(config, require_enabled=True)
        return True
    except (RuntimeError, ValueError):
        return False


def _set_worker_statement_timeout(db: Session) -> None:
    # The value is a validated bounded integer from Settings, never user input.
    seconds = get_settings().notification_db_statement_timeout_seconds
    db.execute(text(f"SET LOCAL statement_timeout = '{seconds}s'"))


def _claim(db: Session, limit: int) -> list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
    now = utcnow()
    stale_before = now - timedelta(seconds=get_settings().notification_claim_timeout_seconds)
    ready = or_(
        and_(NotificationDelivery.status == "pending", or_(NotificationDelivery.next_retry_at.is_(None), NotificationDelivery.next_retry_at <= now)),
        and_(NotificationDelivery.status == "processing", NotificationDelivery.claimed_at <= stale_before),
    )
    rows = db.scalars(select(NotificationDelivery).where(ready).order_by(NotificationDelivery.created_at, NotificationDelivery.id).limit(limit).with_for_update(skip_locked=True)).all()
    claimed = []
    for row in rows:
        token = uuid.uuid4()
        row.status = "processing"
        row.claimed_at = now
        row.claim_token = token
        row.attempt_count += 1
        row.last_attempt_at = now
        row.failure_reason = None
        claimed.append((row.id, row.event_id, token))
    db.commit()
    return claimed


def _finish(db: Session, delivery_id: uuid.UUID, token: uuid.UUID, error: Exception | None) -> bool:
    row = db.scalar(select(NotificationDelivery).where(NotificationDelivery.id == delivery_id, NotificationDelivery.claim_token == token, NotificationDelivery.status == "processing").with_for_update())
    if row is None:
        db.rollback()
        return False
    now = utcnow()
    permanent = isinstance(error, (email_delivery.PermanentEmailDeliveryError, NotificationValidationError))
    if error is None:
        row.status = "sent"
        row.sent_at = now
        row.retryable = False
        row.failure_reason = None
    elif permanent or row.attempt_count >= row.max_attempts:
        row.status = "failed"
        row.retryable = False
        row.next_retry_at = None
        row.failure_reason = str(error)[:255]
    else:
        row.status = "pending"
        row.retryable = True
        delay = min(get_settings().notification_retry_base_seconds * (2 ** min(row.attempt_count - 1, 10)), 86400)
        row.next_retry_at = now + timedelta(seconds=delay)
        row.failure_reason = "Temporary mail delivery failure; a bounded retry is scheduled."
    row.claimed_at = None
    row.claim_token = None
    event_id = row.event_id
    status = row.status
    record_audit(db, user_id=None, action="NOTIFICATION_DELIVERY_" + status.upper(), record_type="notification_delivery",
                 record_ref=str(row.id), new_value={"status": status, "attempt_count": row.attempt_count},
                 details="Delivery attempt outcome recorded; message content and credentials excluded.")
    deliveries = db.scalars(select(NotificationDelivery).where(NotificationDelivery.event_id == event_id)).all()
    event = db.get(NotificationEvent, event_id)
    if event and all(delivery.status in {"sent", "failed", "skipped"} for delivery in deliveries):
        event.status = "failed" if any(delivery.status == "failed" for delivery in deliveries) else "complete"
        event.processed_at = now
    elif event:
        event.status = "processing"
    db.commit()
    return True


def process_batch(db_factory: Callable[[], Session], *, limit: int | None = None, sender=email_delivery.send_notification_email) -> int:
    """Claim and send one bounded batch. SMTP is always outside the claim transaction."""
    session = db_factory()
    try:
        _set_worker_statement_timeout(session)
        if not _ready(session):
            session.rollback()
            return 0
        claimed = _claim(session, limit or 10)
    finally:
        session.close()
    completed = 0
    for delivery_id, event_id, token in claimed:
        db = db_factory()
        try:
            _set_worker_statement_timeout(db)
            delivery = db.get(NotificationDelivery, delivery_id)
            event = db.get(NotificationEvent, event_id)
            if delivery is None or event is None:
                db.rollback()
                continue
            subject, body = _render(event)
            recipient = delivery.recipient_email
            db.commit()
            try:
                sender(db, recipient, subject, body)
                error = None
            except Exception as exc:
                LOGGER.warning("Notification delivery failed (type=%s)", type(exc).__name__)
                error = exc if isinstance(exc, (email_delivery.PermanentEmailDeliveryError, NotificationValidationError)) else RuntimeError("Temporary mail delivery failure.")
            _set_worker_statement_timeout(db)
            completed += int(_finish(db, delivery_id, token, error))
        except Exception as exc:
            db.rollback()
            LOGGER.error("Notification worker could not record an outcome (type=%s)", type(exc).__name__)
        finally:
            db.close()
    return completed


def retry_delivery(db: Session, delivery_id: uuid.UUID, *, actor_id: uuid.UUID) -> NotificationDelivery:
    row = db.scalar(select(NotificationDelivery).where(NotificationDelivery.id == delivery_id).with_for_update())
    if row is None:
        raise LookupError("Notification delivery was not found.")
    if row.status != "failed" or not row.retryable or row.attempt_count >= row.max_attempts:
        raise NotificationValidationError("This delivery is not eligible for retry.")
    row.status = "pending"
    row.next_retry_at = utcnow()
    row.failure_reason = None
    event = db.get(NotificationEvent, row.event_id)
    if event:
        event.status = "pending"
        event.processed_at = None
    record_audit(db, user_id=actor_id, action="NOTIFICATION_DELIVERY_RETRY_REQUESTED", record_type="notification_delivery",
                 record_ref=str(row.id), details="An eligible failed notification delivery was queued for retry.")
    db.flush()
    return row
