import uuid

from sqlalchemy import select

from app.models import AuditLog


def test_reference_management_is_restricted_audited_and_relationship_checked(client, actors, db):
    officer = actors["headers"]["officer"]
    admin = actors["headers"]["admin"]
    denied = client.post("/api/reference/fraud-types", json={"name": "Synthetic Category"}, headers=officer)
    assert denied.status_code == 403

    created = client.post("/api/reference/fraud-types", json={"name": "Synthetic Approved Category"}, headers=admin)
    assert created.status_code == 201, created.text
    category_id = created.json()["id"]
    subtype = client.post("/api/reference/fraud-subtypes", json={"fraud_type_id": category_id, "name": "Synthetic Type"}, headers=admin)
    assert subtype.status_code == 201, subtype.text
    invalid = client.post("/api/reference/fraud-subtypes", json={"fraud_type_id": str(uuid.uuid4()), "name": "Invalid Parent"}, headers=admin)
    assert invalid.status_code == 422

    channels = client.put("/api/reference/channels", json={"values": ["Approved Synthetic Channel"]}, headers=admin)
    assert channels.status_code == 200 and "Approved Synthetic Channel" in channels.json()
    assert "Approved Synthetic Channel" in client.get("/api/reference/channels", headers=officer).json()
    assert client.post("/api/reference/branches", json={"name": "Synthetic Test Branch", "code": "SYN-TST"}, headers=admin).status_code == 201

    actions = db.scalars(select(AuditLog.action).where(AuditLog.record_type == "reference")).all()
    assert "REFERENCE_FRAUD_CATEGORY_CREATED" in actions
    assert "REFERENCE_FRAUD_TYPE_CREATED" in actions
    assert "REFERENCE_CHANNELS_UPDATED" in actions
