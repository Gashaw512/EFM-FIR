from datetime import timedelta

import jwt
from sqlalchemy import select

from app.core.security import create_access_token, hash_password, verify_password
from app.models import AppUser, AuditLog, RevokedToken
from tests.conftest import PASSWORD, auth_headers, login, make_user


def test_password_is_hashed_with_argon2id(db):
    user = make_user(db, username="hashcheck")
    stored = db.scalar(select(AppUser.password_hash).where(AppUser.id == user.id))
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored
    assert verify_password(PASSWORD, stored) and not verify_password("wrong", stored)
    assert hash_password(PASSWORD) != hash_password(PASSWORD)  # salted


def test_successful_login_and_me(client, db):
    make_user(db, username="alice", role="EFM Officer", full_name="Alice Synthetic")
    res = login(client, "alice")
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 1800
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    data = me.json()
    assert data["username"] == "alice" and data["roles"] == ["EFM Officer"]
    assert "incident.create" in data["permissions"] and "user.manage" not in data["permissions"]
    assert "password_hash" not in data


def test_username_is_case_insensitive(client, db):
    make_user(db, username="bob")
    assert login(client, "  BOB ").status_code == 200


def test_invalid_password_and_unknown_user_are_indistinguishable(client, db):
    make_user(db, username="carol")
    bad_pw = login(client, "carol", "Wrong-Password-1")
    unknown = login(client, "nobody")
    assert bad_pw.status_code == unknown.status_code == 401
    assert bad_pw.json() == unknown.json()


def test_inactive_account_cannot_login_even_with_correct_password(client, db):
    make_user(db, username="dave", active=False)
    assert login(client, "dave").status_code == 401
    actions = [a for (a,) in db.execute(select(AuditLog.action))]
    assert "LOGIN_REJECTED" in actions


def test_login_events_audited_without_secrets(client, db):
    make_user(db, username="erin")
    login(client, "erin")
    login(client, "erin", "Wrong-Password-1")
    rows = db.scalars(select(AuditLog)).all()
    assert {r.action for r in rows} == {"LOGIN", "LOGIN_FAILED"}
    blob = " ".join(str(r.details) + str(r.new_value) + str(r.previous_value) for r in rows)
    assert PASSWORD not in blob and "Wrong-Password-1" not in blob


def test_missing_and_malformed_tokens_rejected(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401


def test_expired_token_rejected(client, db):
    user = make_user(db, username="frank")
    token, _, _ = create_access_token(user.id, expires_delta=timedelta(seconds=-5))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    live, _, _ = create_access_token(user.id, expires_delta=timedelta(minutes=5))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {live}"}).status_code == 200


def test_token_signed_with_other_secret_or_alg_none_rejected(client, db):
    user = make_user(db, username="gina")
    forged = jwt.encode({"sub": str(user.id), "jti": "x", "iat": 1, "exp": 4102444800, "iss": "efm-fir"}, "x" * 40, algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    unsigned = jwt.encode({"sub": str(user.id), "jti": "x", "iat": 1, "exp": 4102444800, "iss": "efm-fir"}, None, algorithm="none")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {unsigned}"}).status_code == 401


def test_logout_revokes_token(client, db):
    make_user(db, username="hank")
    headers = auth_headers(client, "hank")
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert db.scalar(select(RevokedToken.jti)) is not None


def test_token_of_deactivated_user_stops_working(client, db):
    user = make_user(db, username="ivy")
    headers = auth_headers(client, "ivy")
    user.is_active = False
    db.commit()
    assert client.get("/api/auth/me", headers=headers).status_code == 401
