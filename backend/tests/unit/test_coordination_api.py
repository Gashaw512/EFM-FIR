from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.deps import AuthContext, get_auth_context
from app.api.coordination import router
from app.core.permissions import (
    COORDINATION_ASSIGN, COORDINATION_CLOSE, COORDINATION_CREATE,
    COORDINATION_RESPOND, COORDINATION_REVIEW, COORDINATION_VIEW,
    COORDINATION_VIEW_ALL, EFM_MANAGER, EFM_OFFICER, EFM_SUPERVISOR,
    READ_ONLY, ROLE_PERMISSIONS, SYSTEM_ADMINISTRATOR,
)
from app.db.session import get_db
from app.schemas.coordination import CoordinationCreate, CoordinationReviewCreate


@pytest.mark.parametrize("method,path,body", [
    ("get", "/api/coordination/requests", None),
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


def test_coordination_permissions_follow_least_privilege_role_assignments():
    assert COORDINATION_VIEW in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_CREATE in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_RESPOND in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_ASSIGN not in ROLE_PERMISSIONS[EFM_OFFICER]
    assert COORDINATION_VIEW_ALL in ROLE_PERMISSIONS[EFM_MANAGER]
    assert COORDINATION_REVIEW in ROLE_PERMISSIONS[EFM_SUPERVISOR]
    for role in (READ_ONLY, SYSTEM_ADMINISTRATOR):
        assert not any(permission.startswith("coordination.request.") for permission in ROLE_PERMISSIONS[role])


def test_coordination_inputs_reject_blank_or_invalid_review_data():
    with pytest.raises(ValidationError):
        CoordinationCreate(incident_id=uuid4(), department_id=uuid4(), subject="  ", description="valid enough text")
    with pytest.raises(ValidationError):
        CoordinationReviewCreate(decision="Rejected", reason="Synthetic reason")

