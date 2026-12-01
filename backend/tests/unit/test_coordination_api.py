from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.api.deps import AuthContext, get_auth_context
from app.api.coordination import router
from app.core.permissions import (
    COORDINATION_ASSIGN, COORDINATION_CLOSE, COORDINATION_CREATE,
    COORDINATION_RESPOND, COORDINATION_REVIEW, COORDINATION_VIEW,
    COORDINATION_VIEW_ALL, EFM_MANAGER, EFM_OFFICER, EFM_SUPERVISOR,
    READ_ONLY, ROLE_PERMISSIONS, SYSTEM_ADMINISTRATOR, DEPARTMENT_REQUEST_PARTICIPANT,
    DEPARTMENT_USER, DEPARTMENT_ALLOWED_PERMISSIONS, EFM_USER, INCIDENT_VIEW,
)
from app.db.session import get_db
from app.schemas.coordination import CoordinationCreate, CoordinationReviewCreate


@pytest.mark.parametrize("method,path,body", [
    ("get", "/api/coordination/requests", None),
    ("get", "/api/coordination/requests/summary", None),
    ("post", "/api/coordination/requests", {"incident_id": str(uuid4()), "department_id": str(uuid4()), "subject": "Synthetic request", "description": "Synthetic request detail text"}),
    ("get", f"/api/coordination/requests/{uuid4()}", None),
    ("post", f"/api/coordination/requests/{uuid4()}/assign", {"department_id": str(uuid4()), "reason": "Synthetic assignment reason"}),
    ("post", f"/api/coordination/requests/{uuid4()}/start", None),
    ("post", f"/api/coordination/requests/{uuid4()}/responses", {"response": "Synthetic response text"}),
    ("post", f"/api/coordination/requests/{uuid4()}/review", {"decision": "Accepted", "reason": "Synthetic review reason"}),
    ("post", f"/api/coordination/requests/{uuid4()}/close", {"reason": "Synthetic closure reason"}),
    ("post", f"/api/coordination/requests/{uuid4()}/reopen", {"reason": "Synthetic reopen reason"}),
    ("post", f"/api/coordination/requests/{uuid4()}/escalation-draft", None),
    ("get", "/api/coordination/requests/references/departments", None),
    ("get", f"/api/coordination/requests/references/departments/{uuid4()}/members", None),
])
def test_coordination_apis_deny_users_without_explicit_permissions(method, path, body):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid4()), permissions=set(), jti="synthetic-test",
        token_expires_at=datetime.now(UTC),
    )
    app.dependency_overrides[get_db] = lambda: object()
    client = TestClient(app)
    response = getattr(client, method)(path, json=body) if body is not None else getattr(client, method)(path)
    assert response.status_code == 403


def test_request_list_accepts_user_selected_due_through_date(monkeypatch):
    from datetime import date
    from app.core.permissions import COORDINATION_VIEW
    from app.services import coordination as service

    app = FastAPI()
    app.include_router(router, prefix="/api")
    user = SimpleNamespace(id=uuid4())
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=user, permissions={COORDINATION_VIEW}, jti="synthetic-test",
        token_expires_at=datetime.now(UTC), user_category=EFM_USER,
    )
    app.dependency_overrides[get_db] = lambda: object()
    observed = {}

    def list_requests(*args, **kwargs):
        observed.update(kwargs)
        return {"items": [], "total": 0, "page": 1, "page_size": 20}

    monkeypatch.setattr(service, "list_requests", list_requests)
    response = TestClient(app).get("/api/coordination/requests", params={"due_through": "2026-12-15"})

    assert response.status_code == 200
    assert observed["due_through"] == date(2026, 12, 15)


@pytest.mark.parametrize("method,path", [
    ("post", f"/api/coordination/requests/{uuid4()}/attachments"),
    ("post", f"/api/coordination/requests/{uuid4()}/responses/{uuid4()}/attachments"),
    ("get", f"/api/coordination/requests/{uuid4()}/attachments/{uuid4()}/download"),
    ("post", f"/api/coordination/requests/{uuid4()}/attachments/{uuid4()}/scan"),
    ("post", f"/api/coordination/requests/{uuid4()}/attachments/{uuid4()}/withdraw"),
])
def test_coordination_attachment_routes_deny_missing_permissions(method, path):
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid4()), permissions=set(), jti="synthetic-test",
        token_expires_at=datetime.now(UTC),
    )
    app.dependency_overrides[get_db] = lambda: object()
    client = TestClient(app)
    if method == "post" and path.endswith("/attachments"):
        response = client.post(path, files={"file": ("synthetic.pdf", b"%PDF-1.7\nsynthetic")})
    elif method == "post" and path.endswith("/withdraw"):
        response = client.post(path, json={"reason": "Synthetic withdrawal reason"})
    else:
        response = getattr(client, method)(path)
    assert response.status_code == 403


def test_coordination_permissions_follow_least_privilege_role_assignments():
    assert COORDINATION_VIEW in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_CREATE in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_RESPOND in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_ASSIGN not in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_VIEW_ALL in ROLE_PERMISSIONS[EFM_MANAGER]
    assert COORDINATION_REVIEW in ROLE_PERMISSIONS[EFM_SUPERVISOR]
    for role in (READ_ONLY, SYSTEM_ADMINISTRATOR):
        assert not any(permission.startswith("coordination.request.") for permission in ROLE_PERMISSIONS[role])
    assert set(ROLE_PERMISSIONS[DEPARTMENT_REQUEST_PARTICIPANT]) == DEPARTMENT_ALLOWED_PERMISSIONS
    assert INCIDENT_VIEW not in ROLE_PERMISSIONS[DEPARTMENT_REQUEST_PARTICIPANT]


def test_department_user_queue_does_not_require_incident_registry_permission(monkeypatch):
    import app.api.coordination as coordination_api

    monkeypatch.setattr(coordination_api.service, "list_requests", lambda *args, **kwargs: {
        "items": [], "total": 0, "page": 1, "page_size": 20,
    })
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid4()), permissions={COORDINATION_VIEW},
        jti="synthetic-department-user", token_expires_at=datetime.now(UTC),
        user_category=DEPARTMENT_USER,
    )
    app.dependency_overrides[get_db] = lambda: object()
    response = TestClient(app).get("/api/coordination/requests")
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_department_user_cannot_create_request_even_if_permissions_are_misconfigured():
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_auth_context] = lambda: AuthContext(
        user=SimpleNamespace(id=uuid4()), permissions={COORDINATION_CREATE, INCIDENT_VIEW},
        jti="synthetic-department-user", token_expires_at=datetime.now(UTC),
        user_category=DEPARTMENT_USER,
    )
    app.dependency_overrides[get_db] = lambda: object()
    response = TestClient(app).post("/api/coordination/requests", json={
        "incident_id": str(uuid4()), "department_id": str(uuid4()),
        "subject": "Synthetic request", "description": "Synthetic request detail text",
    })
    assert response.status_code == 403


def test_department_request_scope_cannot_be_widened_by_view_all_permission():
    from fastapi import HTTPException
    from app.services.coordination import _visible_request

    class CapturingSession:
        statement = None

        def scalar(self, statement):
            self.statement = statement
            return None

    session = CapturingSession()
    with pytest.raises(HTTPException) as error:
        _visible_request(session, uuid4(), uuid4(), {COORDINATION_VIEW_ALL}, user_category=DEPARTMENT_USER)
    assert error.value.status_code == 404
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "department_memberships" in sql
    assert "departments.is_active" in sql
    assert "coordination_requests.requested_by_id =" not in sql


@pytest.mark.parametrize("fraud_type_id", [None, uuid4()])
def test_request_without_ownership_uses_selected_active_department(
    monkeypatch, fraud_type_id
):
    from app.models import CoordinationAssignment, CoordinationRequest, Incident
    from app.services import coordination as service

    incident_id, department_id, actor_id = uuid4(), uuid4(), uuid4()
    incident = SimpleNamespace(id=incident_id, fraud_type_id=fraud_type_id,
                               incident_date=None, date_detected=None)
    department = SimpleNamespace(id=department_id, code="SYN-OPS")

    class Session:
        def __init__(self):
            self.added = []
            self.department_validation = None

        def get(self, model, identifier):
            return incident if model is Incident and identifier == incident_id else None

        def add(self, item):
            self.added.append(item)

        def flush(self):
            for item in self.added:
                if isinstance(item, CoordinationRequest) and item.id is None:
                    item.id = uuid4()

    session = Session()

    def validate_selected_department(db, selected_department_id, assigned_user_id, when):
        assert db is session
        assert selected_department_id == department_id
        assert assigned_user_id is None
        session.department_validation = selected_department_id
        return department

    monkeypatch.setattr(service, "_validate_department_user", validate_selected_department)
    events = []
    monkeypatch.setattr(service, "_event", lambda *args, **kwargs: events.append(args))
    monkeypatch.setattr(service, "_commit", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "request_detail", lambda *args, **kwargs: {"id": "synthetic-request"})
    if fraud_type_id is not None:
        monkeypatch.setattr("app.services.organization.fraud_type_ownership", lambda *args, **kwargs: {
            "primary_department_id": None, "supporting_departments": [], "needs_review": False,
        })

    result = service.create_request(
        session,
        CoordinationCreate(
            incident_id=incident_id,
            department_id=department_id,
            subject="Request synthetic review",
            description="Please review this synthetic incident information.",
        ),
        actor_id,
        {INCIDENT_VIEW, COORDINATION_CREATE},
        user_category=EFM_USER,
    )

    assert result == {"id": "synthetic-request"}
    assert session.department_validation == department_id
    assert any(isinstance(item, CoordinationRequest) for item in session.added)
    assignment = next(item for item in session.added if isinstance(item, CoordinationAssignment))
    assert assignment.reason == "No effective Fraud Type ownership mapping; recipient selected manually."
    assert events[0][4] == assignment.reason
    assert events[0][6]["routing_mode"] == "manual"


def test_configured_route_exception_requires_existing_assignment_authority_and_reason():
    from fastapi import HTTPException
    from app.core.permissions import COORDINATION_ASSIGN
    from app.services.coordination import _initial_routing

    department_id = uuid4()
    ownership = {"primary_department_id": uuid4(), "supporting_departments": [], "needs_review": False}
    with pytest.raises(HTTPException) as error:
        _initial_routing(ownership, department_id, {INCIDENT_VIEW}, "A detailed reason")
    assert error.value.status_code == 403

    with pytest.raises(HTTPException) as error:
        _initial_routing(ownership, department_id, {INCIDENT_VIEW, COORDINATION_ASSIGN}, None)
    assert error.value.status_code == 422

    assert _initial_routing(None, department_id, {INCIDENT_VIEW, COORDINATION_CREATE}, None)[0] == "manual"


def test_incident_supporting_department_uses_existing_assignment_authority():
    from fastapi import HTTPException
    from app.services.coordination import _initial_routing
    from app.core.permissions import COORDINATION_ASSIGN

    primary, supporting = uuid4(), uuid4()
    ownership = {"primary_department_id": primary,
                 "supporting_departments": [{"id": supporting}], "needs_review": False}
    assert _initial_routing(ownership, primary, {INCIDENT_VIEW}, None)[0] == "ownership"
    with pytest.raises(HTTPException) as error:
        _initial_routing(ownership, supporting, {INCIDENT_VIEW}, "Synthetic reason")
    assert error.value.status_code == 403
    assert _initial_routing(ownership, supporting, {INCIDENT_VIEW, COORDINATION_ASSIGN}, "Synthetic incident support") == ("exception", "Synthetic incident support")


def test_coordination_inputs_reject_blank_or_invalid_review_data():
    with pytest.raises(ValidationError):
        CoordinationCreate(incident_id=uuid4(), department_id=uuid4(), subject="  ", description="valid enough text")
    with pytest.raises(ValidationError):
        CoordinationReviewCreate(decision="Rejected", reason="Synthetic reason")

