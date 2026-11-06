from sqlalchemy import select

from app.models import AuditLog
from tests.conftest import PASSWORD, auth_headers, login, make_user

NEW = {"username": "new.officer", "full_name": "New Officer", "email": "new.officer@example.test",
       "password": "Another-Pass-456", "roles": ["EFM Officer"]}


def test_admin_creates_user_who_can_log_in(client, actors):
    res = client.post("/api/users", json=NEW, headers=actors["headers"]["admin"])
    assert res.status_code == 201
    body = res.json()
    assert body["roles"] == ["EFM Officer"] and body["is_active"] is True and body["created_at"]
    assert "password" not in body and "password_hash" not in body
    assert login(client, "new.officer", "Another-Pass-456").status_code == 200


def test_non_admins_cannot_manage_users(client, actors):
    for key in ("manager", "supervisor", "officer", "readonly"):
        h = actors["headers"][key]
        assert client.post("/api/users", json=NEW, headers=h).status_code == 403
        assert client.patch(f"/api/users/{actors['users']['officer'].id}", json={"full_name": "X"}, headers=h).status_code == 403
        assert client.get("/api/users", headers=h).status_code == 403


def test_validation_rules(client, actors):
    h = actors["headers"]["admin"]
    assert client.post("/api/users", json={**NEW, "password": "short"}, headers=h).status_code == 422
    assert client.post("/api/users", json={**NEW, "password": "alllowercase123456"}, headers=h).status_code == 422
    assert client.post("/api/users", json={**NEW, "username": "Bad Name!"}, headers=h).status_code == 422
    assert client.post("/api/users", json={**NEW, "roles": []}, headers=h).status_code == 422
    assert client.post("/api/users", json={**NEW, "roles": ["No Such Role"]}, headers=h).status_code == 422
    assert client.post("/api/users", json={**NEW, "email": "not-an-email"}, headers=h).status_code == 422


def test_duplicate_username_and_email_conflict(client, actors):
    h = actors["headers"]["admin"]
    assert client.post("/api/users", json=NEW, headers=h).status_code == 201
    assert client.post("/api/users", json=NEW, headers=h).status_code == 409
    assert client.post("/api/users", json={**NEW, "username": "other.user"}, headers=h).status_code == 409


def test_list_search_filter_and_pagination(client, actors, db):
    h = actors["headers"]["admin"]
    make_user(db, username="searchable.person", role="EFM Supervisor", full_name="Zelda Searchable")
    res = client.get("/api/users", params={"search": "zelda"}, headers=h).json()
    assert res["total"] == 1 and res["items"][0]["username"] == "searchable.person"
    res = client.get("/api/users", params={"role": "EFM Supervisor"}, headers=h).json()
    assert {u["username"] for u in res["items"]} == {"supervisor", "searchable.person"}
    res = client.get("/api/users", params={"page_size": 2, "page": 1}, headers=h).json()
    assert len(res["items"]) == 2 and res["total"] == 6
    res2 = client.get("/api/users", params={"page_size": 2, "page": 3}, headers=h).json()
    assert len(res2["items"]) == 2
    make_user(db, username="off.user", active=False)
    res = client.get("/api/users", params={"is_active": "false"}, headers=h).json()
    assert [u["username"] for u in res["items"]] == ["off.user"]


def test_edit_roles_and_deactivate(client, actors):
    h = actors["headers"]["admin"]
    uid = actors["users"]["officer"].id
    res = client.patch(f"/api/users/{uid}", json={"roles": ["EFM Supervisor", "EFM Officer"], "full_name": "Renamed"}, headers=h)
    assert res.status_code == 200 and res.json()["roles"] == ["EFM Officer", "EFM Supervisor"]
    assert res.json()["full_name"] == "Renamed"
    res = client.patch(f"/api/users/{uid}", json={"is_active": False}, headers=h)
    assert res.json()["is_active"] is False
    assert login(client, "officer").status_code == 401
    assert client.get("/api/auth/me", headers=actors["headers"]["officer"]).status_code == 401
    assert client.patch(f"/api/users/{uid}", json={"is_active": True}, headers=h).json()["is_active"] is True
    assert login(client, "officer").status_code == 200


def test_admin_password_reset(client, actors):
    h = actors["headers"]["admin"]
    uid = actors["users"]["readonly"].id
    assert client.patch(f"/api/users/{uid}", json={"password": "Reset-Password-789"}, headers=h).status_code == 200
    assert login(client, "readonly").status_code == 401
    assert login(client, "readonly", "Reset-Password-789").status_code == 200


def test_admin_cannot_lock_themselves_out(client, actors):
    h = actors["headers"]["admin"]
    me = actors["users"]["admin"].id
    assert client.patch(f"/api/users/{me}", json={"is_active": False}, headers=h).status_code == 400
    assert client.patch(f"/api/users/{me}", json={"roles": ["EFM Officer"]}, headers=h).status_code == 400


def test_last_active_administrator_is_protected(client, actors, db):
    h = actors["headers"]["admin"]
    second = make_user(db, username="admin2", role="System Administrator")
    assert client.patch(f"/api/users/{second.id}", json={"is_active": False}, headers=h).status_code == 200
    # admin2 is now inactive; the acting admin is the only active one and cannot be removed by themselves.
    assert client.patch(f"/api/users/{actors['users']['admin'].id}", json={"is_active": False}, headers=h).status_code == 400


def test_user_not_found(client, actors):
    import uuid
    assert client.get(f"/api/users/{uuid.uuid4()}", headers=actors["headers"]["admin"]).status_code == 404


def test_user_admin_actions_audited_without_passwords(client, actors, db):
    h = actors["headers"]["admin"]
    client.post("/api/users", json=NEW, headers=h)
    uid = actors["users"]["officer"].id
    client.patch(f"/api/users/{uid}", json={"password": "Reset-Password-789", "is_active": False}, headers=h)
    rows = db.scalars(select(AuditLog).where(AuditLog.record_type == "user")).all()
    assert {r.action for r in rows} == {"USER_CREATED", "USER_UPDATED"}
    blob = " ".join(str(r.new_value) + str(r.previous_value) + str(r.details) for r in rows)
    assert "Reset-Password-789" not in blob and "Another-Pass-456" not in blob
    upd = next(r for r in rows if r.action == "USER_UPDATED")
    assert upd.user_id == actors["users"]["admin"].id and upd.previous_value["is_active"] is True and upd.new_value["is_active"] is False
