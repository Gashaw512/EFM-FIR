from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.schemas.incident import IncidentConfirmationChange, IncidentStatusChange


class Session:
    def __init__(self, objects):
        self.objects = objects
        self.added = []
        self.committed = False

    def get(self, model, object_id):
        return self.objects.get((model, object_id))

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.committed = True


def test_incident_subtype_is_validated_independently_from_category():
    from app.models import FraudSubtype, FraudType
    from app.services.incidents import _validate_type_pair

    category_id, subtype_id = uuid4(), uuid4()
    category = SimpleNamespace(id=category_id, is_active=True)
    subtype = SimpleNamespace(id=subtype_id, is_active=True, fraud_type_id=uuid4())
    db = Session({(FraudType, category_id): category, (FraudSubtype, subtype_id): subtype})

    _validate_type_pair(db, category_id, subtype_id)


def test_inactive_subtype_cannot_be_selected_for_new_incident():
    from app.models import FraudSubtype, FraudType
    from app.services.incidents import _validate_type_pair

    category_id, subtype_id = uuid4(), uuid4()
    category = SimpleNamespace(id=category_id, is_active=True)
    subtype = SimpleNamespace(id=subtype_id, is_active=False, fraud_type_id=None)
    db = Session({(FraudType, category_id): category, (FraudSubtype, subtype_id): subtype})

    with pytest.raises(HTTPException) as error:
        _validate_type_pair(db, category_id, subtype_id)
    assert error.value.status_code == 422


def test_subtype_reference_can_be_created_without_parent_type():
    from app.api.reference import SubtypeCreate

    assert SubtypeCreate(name="Independent scheme").fraud_type_id is None


@pytest.mark.parametrize(("current_name", "target_name"), [
    ("Submitted", "Under Review"),
    ("Submitted", "Rejected"),
    ("Under Review", "Pending Approval"),
    ("Under Investigation", "Closed"),
])
def test_incident_registrar_cannot_self_review_even_with_reviewer_permission(monkeypatch, current_name, target_name):
    from app.models import Incident, IncidentStatus
    from app.services import incidents

    registrar_id, incident_id, current_id, target_id = uuid4(), uuid4(), uuid4(), uuid4()
    incident = SimpleNamespace(id=incident_id, registered_by_id=registrar_id,
                               status_id=current_id, incident_ref="SYN-INC-001")
    current = SimpleNamespace(id=current_id, name=current_name)
    target = SimpleNamespace(id=target_id, name=target_name, is_active=True)
    db = Session({(Incident, incident_id): incident, (IncidentStatus, target_id): target,
                  (IncidentStatus, current_id): current})

    with pytest.raises(HTTPException) as error:
        incidents.change_status(db, incident_id,
            IncidentStatusChange(status_id=target_id, reason="Synthetic review reason"), registrar_id)

    assert error.value.status_code == 403
    assert not db.committed
    assert db.added == []


def test_independent_reviewer_can_move_submitted_incident_to_review(monkeypatch):
    from app.models import Incident, IncidentStatus
    from app.services import incidents

    registrar_id, reviewer_id, incident_id, current_id, target_id = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
    incident = SimpleNamespace(id=incident_id, registered_by_id=registrar_id,
                               status_id=current_id, incident_ref="SYN-INC-002", last_updated_by_id=None)
    current = SimpleNamespace(id=current_id, name="Submitted")
    target = SimpleNamespace(id=target_id, name="Under Review", is_active=True)
    db = Session({(Incident, incident_id): incident, (IncidentStatus, target_id): target,
                  (IncidentStatus, current_id): current})
    monkeypatch.setattr(incidents, "record_audit", lambda *args, **kwargs: None)
    monkeypatch.setattr(incidents, "_detail", lambda _db, _id: "updated")

    result = incidents.change_status(db, incident_id,
        IncidentStatusChange(status_id=target_id, reason="Independent review started"), reviewer_id)

    assert result == "updated"
    assert incident.status_id == target_id
    assert incident.last_updated_by_id == reviewer_id
    assert db.committed
    assert len(db.added) == 1


def test_registrant_reopen_is_not_treated_as_review_or_approval(monkeypatch):
    from app.models import Incident, IncidentStatus
    from app.services import incidents

    actor_id, incident_id, current_id, target_id = uuid4(), uuid4(), uuid4(), uuid4()
    incident = SimpleNamespace(id=incident_id, registered_by_id=actor_id,
                               status_id=current_id, incident_ref="SYN-INC-004", last_updated_by_id=None)
    current = SimpleNamespace(id=current_id, name="Closed")
    target = SimpleNamespace(id=target_id, name="Reopened", is_active=True)
    db = Session({(Incident, incident_id): incident, (IncidentStatus, target_id): target,
                  (IncidentStatus, current_id): current})
    monkeypatch.setattr(incidents, "record_audit", lambda *args, **kwargs: None)
    monkeypatch.setattr(incidents, "_detail", lambda _db, _id: "updated")

    assert incidents.change_status(db, incident_id,
        IncidentStatusChange(status_id=target_id, reason="Synthetic reopen reason"), actor_id) == "updated"
    assert incident.status_id == target_id
    assert db.committed


def test_incident_registrar_cannot_confirm_or_reverse_fraud_decision():
    from app.models import Incident
    from app.services import incidents

    registrar_id, incident_id = uuid4(), uuid4()
    incident = SimpleNamespace(id=incident_id, registered_by_id=registrar_id,
                               is_confirmed_fraud=False, incident_ref="SYN-INC-003")
    db = Session({(Incident, incident_id): incident})

    with pytest.raises(HTTPException) as error:
        incidents.change_confirmation(db, incident_id,
            IncidentConfirmationChange(is_confirmed_fraud=True, reason="Synthetic decision reason"), registrar_id)

    assert error.value.status_code == 403
    assert not db.committed
    assert db.added == []
