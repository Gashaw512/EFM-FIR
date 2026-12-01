from __future__ import annotations

import uuid
import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.api.notifications import router
from app.core.permissions import SYSTEM_HEALTH_MANAGE
from app.models import NotificationDelivery, NotificationEvent
from app.services import email_delivery, notifications
from app.services.notification_worker import run_notification_worker


class Result:
    def __init__(self, value=None, rowcount=1):
        self.value = value
        self.rowcount = rowcount

    def scalar_one_or_none(self):
        return self.value


class EnqueueDb:
    def __init__(self, *, existing=False):
        self.existing = existing
        self.executed = 0
        self.added = []
        self.user_id = uuid.uuid4()
        self.event_id = uuid.uuid4()

    def execute(self, _statement):
        self.executed += 1
        if self.executed == 1:
            return Result(None if self.existing else self.event_id)
        return Result(rowcount=1)

    def scalar(self, _statement):
        return SimpleNamespace(id=self.event_id)

    def scalars(self, _statement):
        return SimpleNamespace(all=lambda: [SimpleNamespace(id=self.user_id, email="worker@example.org", is_active=True)])

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass

    def get(self, _model, _key):
        return SimpleNamespace(status="pending", processed_at=None)


def test_enqueue_creates_event_and_delivery_without_committing(monkeypatch):
    db = EnqueueDb()
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(notification_max_attempts=4))
    result = notifications.enqueue_notification(db, event_type="coordination.new_response", event_reference="REQ-1",
        idempotency_key="response:1", recipient_resolver=lambda _db, _ref: [db.user_id, db.user_id],
        safe_context={"request_reference": "REQ-1", "action_url": "/coordination/requests/1"})
    assert result == {"event_id": db.event_id, "created": True, "deliveries_created": 1}
    assert db.executed == 2
    assert not hasattr(db, "commit")
    audits = [row for row in db.added if getattr(row, "action", "") == "NOTIFICATION_EVENT_QUEUED"]
    assert len(audits) == 1
    assert audits[0].new_value == {"event_type": "coordination.new_response"}


def test_duplicate_idempotency_key_does_not_resolve_or_add_recipients(monkeypatch):
    db = EnqueueDb(existing=True)
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(notification_max_attempts=4))
    result = notifications.enqueue_notification(db, event_type="coordination.new_response", event_reference="REQ-1",
        idempotency_key="response:1", recipient_resolver=lambda *_: pytest.fail("duplicate should not resolve recipients"))
    assert result == {"event_id": db.event_id, "created": False, "deliveries_created": 0}
    assert db.executed == 1


@pytest.mark.parametrize("event_type", ["sql.execute", "arbitrary.event", ""])
def test_unknown_event_type_rejected(event_type):
    with pytest.raises(notifications.NotificationValidationError):
        notifications.enqueue_notification(None, event_type=event_type, event_reference=None, idempotency_key="x", recipient_resolver=lambda *_: [])


@pytest.mark.parametrize("context", [
    {"customer_name": "Confidential"}, {"narrative": "incident facts"}, {"action_url": "https://example.org"},
    {"action_url": "//external.example"}, {"incident_reference": "bad ref"},
])
def test_context_rejects_unapproved_fields_and_urls(context):
    with pytest.raises(notifications.NotificationValidationError):
        notifications.validate_context(context)


def test_context_accepts_only_short_safe_business_references():
    assert notifications.validate_context({"request_reference": "REQ-100", "department_name": "Operations"}) == {
        "request_reference": "REQ-100", "department_name": "Operations"}


def test_claim_query_uses_skip_locked(monkeypatch):
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(notification_claim_timeout_seconds=300))

    class Db:
        statement = None
        def scalars(self, statement):
            self.statement = statement
            return SimpleNamespace(all=lambda: [])
        def commit(self):
            pass

    db = Db()
    assert notifications._claim(db, 10) == []
    assert db.statement._for_update_arg.skip_locked is True


def test_database_models_enforce_event_and_event_recipient_idempotency():
    event_unique = {tuple(column.name for column in constraint.columns) for constraint in NotificationEvent.__table__.constraints if constraint.__class__.__name__ == "UniqueConstraint"}
    delivery_unique = {tuple(column.name for column in constraint.columns) for constraint in NotificationDelivery.__table__.constraints if constraint.__class__.__name__ == "UniqueConstraint"}
    assert ("idempotency_key",) in event_unique
    assert ("event_id", "recipient_email") in delivery_unique


def test_delivery_admin_routes_require_existing_system_admin_permission():
    for route in router.routes:
        guards = []
        for dependency in route.dependant.dependencies:
            checker = dependency.call
            if getattr(checker, "__name__", "") == "checker":
                guards.extend(cell.cell_contents for cell in checker.__closure__ or ())
        assert SYSTEM_HEALTH_MANAGE in guards


def test_worker_is_disabled_by_default_setting_or_demo(monkeypatch):
    monkeypatch.setattr("app.services.notification_worker.get_settings", lambda: SimpleNamespace(notification_worker_enabled=False, efm_demo_mode=False))
    asyncio.run(run_notification_worker(asyncio.Event()))
    monkeypatch.setattr("app.services.notification_worker.get_settings", lambda: SimpleNamespace(notification_worker_enabled=True, efm_demo_mode=True))
    asyncio.run(run_notification_worker(asyncio.Event()))


def _finish_db():
    delivery = SimpleNamespace(id=uuid.uuid4(), event_id=uuid.uuid4(), claim_token=uuid.uuid4(), status="processing",
        attempt_count=1, max_attempts=3, retryable=True, next_retry_at=None, failure_reason=None, claimed_at=datetime.now(UTC))
    event = SimpleNamespace(status="processing", processed_at=None)

    class Db:
        def scalar(self, _statement): return delivery
        def scalars(self, _statement): return SimpleNamespace(all=lambda: [delivery])
        def get(self, _model, _key): return event
        def add(self, _obj): pass
        def commit(self): pass
        def rollback(self): pass
    return Db(), delivery, event


def test_delivery_success_and_temporary_failure_are_recorded(monkeypatch):
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(notification_retry_base_seconds=10))
    db, delivery, event = _finish_db()
    assert notifications._finish(db, delivery.id, delivery.claim_token, None) is True
    assert delivery.status == "sent" and delivery.sent_at and not delivery.retryable
    assert event.status == "complete"

    db, delivery, _event = _finish_db()
    assert notifications._finish(db, delivery.id, delivery.claim_token, RuntimeError("temporary")) is True
    assert delivery.status == "pending" and delivery.retryable
    assert delivery.next_retry_at is not None
    assert delivery.failure_reason == "Temporary mail delivery failure; a bounded retry is scheduled."


def test_permanent_and_exhausted_failures_do_not_retry(monkeypatch):
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(notification_retry_base_seconds=10))
    db, delivery, _event = _finish_db()
    assert notifications._finish(db, delivery.id, delivery.claim_token, email_delivery.PermanentEmailDeliveryError("bad recipient"))
    assert delivery.status == "failed" and not delivery.retryable and delivery.next_retry_at is None

    db, delivery, _event = _finish_db()
    delivery.attempt_count = delivery.max_attempts
    assert notifications._finish(db, delivery.id, delivery.claim_token, RuntimeError("temporary"))
    assert delivery.status == "failed" and not delivery.retryable


def test_email_unavailable_preserves_queued_work(monkeypatch):
    session = SimpleNamespace(close=lambda: None, rollback=lambda: None, execute=lambda _statement: None)
    monkeypatch.setattr(notifications, "_ready", lambda _db: False)
    monkeypatch.setattr(notifications, "get_settings", lambda: SimpleNamespace(notification_db_statement_timeout_seconds=5))
    assert notifications.process_batch(lambda: session) == 0


@pytest.mark.parametrize("send_error,expected", [(None, None), (RuntimeError("private transport details"), "Temporary mail delivery failure.")])
def test_processing_uses_mock_sender_and_records_bounded_outcome(monkeypatch, send_error, expected):
    delivery_id, event_id, token = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    delivery = SimpleNamespace(recipient_email="staff@example.org")
    event = SimpleNamespace(event_type="incident.assigned", safe_context={"incident_reference": "EFM-1"})
    session = SimpleNamespace(get=lambda model, key: delivery if model is NotificationDelivery else event,
        commit=lambda: None, close=lambda: None, rollback=lambda: None, execute=lambda _statement: None)
    captured = {}
    monkeypatch.setattr(notifications, "_ready", lambda _db: True)
    monkeypatch.setattr(notifications, "_claim", lambda _db, _limit: [(delivery_id, event_id, token)])
    monkeypatch.setattr(notifications, "_finish", lambda _db, _delivery, _token, error: captured.update(error=error) or True)
    monkeypatch.setattr(notifications, "_set_worker_statement_timeout", lambda _db: None)

    def sender(_db, address, subject, body):
        captured.update(address=address, subject=subject, body=body)
        if send_error:
            raise send_error

    assert notifications.process_batch(lambda: session, sender=sender) == 1
    assert captured["address"] == "staff@example.org"
    assert "EFM-1" in captured["body"]
    if expected is None:
        assert captured["error"] is None
    else:
        assert str(captured["error"]) == expected


def test_retry_requires_failed_retryable_delivery(monkeypatch):
    delivery = SimpleNamespace(id=uuid.uuid4(), event_id=uuid.uuid4(), status="failed", retryable=True,
        attempt_count=1, max_attempts=3, next_retry_at=None, failure_reason="temporary")
    event = SimpleNamespace(status="failed", processed_at=datetime.now(UTC))

    class Db:
        def scalar(self, _statement): return delivery
        def get(self, _model, _key): return event
        def add(self, _obj): pass
        def flush(self): pass
    db = Db()
    result = notifications.retry_delivery(db, delivery.id, actor_id=uuid.uuid4())
    assert result.status == "pending" and result.next_retry_at is not None
    assert event.status == "pending" and event.processed_at is None
    delivery.attempt_count = delivery.max_attempts
    with pytest.raises(notifications.NotificationValidationError):
        notifications.retry_delivery(db, delivery.id, actor_id=uuid.uuid4())
