from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy import select

from app.models import (
    AuditLog, EntityIdentifier, FinancialImpact, FraudType, HistoricalIndicator,
    Incident, IncidentStatus, Victim,
)
from app.services import field_crypto


def add_incident(db, user, *, ref, when, fraud_type, status, exposure="0", loss="0", recovered="0", severity=None):
    fraud_type_row = db.scalar(select(FraudType).where(FraudType.name == fraud_type))
    status_row = db.scalar(select(IncidentStatus).where(IncidentStatus.name == status))
    incident = Incident(incident_ref=ref, incident_date=when, date_detected=when,
        fraud_type_id=fraud_type_row.id, status_id=status_row.id,
        brief_description=f"SYNTHETIC TEST ONLY: {ref}", registered_by_id=user.id, severity=severity)
    db.add(incident)
    db.flush()
    db.add(FinancialImpact(incident_id=incident.id, currency="ETB", total_exposure=Decimal(exposure),
        actual_loss=Decimal(loss), recovered_amount=Decimal(recovered)))
    db.commit()
    return incident


def test_entity_create_update_confirm_and_history(client, actors, db):
    officer = actors["users"]["officer"]
    incident = add_incident(db, officer, ref="EFM-ENT-UAT-001", when=date(2026, 1, 12),
                            fraud_type="Social Engineering Fraud", status="Submitted", severity="High")
    created = client.post("/api/entities", headers=actors["headers"]["officer"], json={
        "entity_type": "Individual", "full_name": "UAT Synthetic Person 101",
        "telephone_number": "+999000000101", "incident_id": str(incident.id),
        "source": "Synthetic UAT source", "evidence_reference": "UAT-EVIDENCE-101",
    })
    assert created.status_code == 201, created.text
    entity = created.json()
    assert entity["full_name"] == "UAT Synthetic Person 101"
    assert entity["associations"][0]["association_status"] == "Reported"

    identifier = db.scalar(select(EntityIdentifier).where(EntityIdentifier.entity_id == entity["id"]))
    assert b"UAT Synthetic Person 101" not in identifier.value_encrypted
    assert len(identifier.lookup_hmac) == 64

    updated = client.patch(f"/api/entities/{entity['id']}", headers=actors["headers"]["officer"], json={
        "alias": "UAT Alias 101", "reason": "Synthetic UAT correction",
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["alias"] == "UAT Alias 101"

    confirmed = client.patch(f"/api/entities/{entity['id']}/incidents/{incident.id}/review",
        headers=actors["headers"]["supervisor"], json={
            "association_status": "Confirmed", "reason": "Synthetic test evidence reviewed",
            "source": "Synthetic UAT evidence", "evidence_reference": "UAT-REVIEW-101", "confidence": "92.00",
        })
    assert confirmed.status_code == 200, confirmed.text
    association = confirmed.json()["associations"][0]
    assert association["association_status"] == "Confirmed"
    assert [row["new_status"] for row in association["history"]] == ["Reported", "Confirmed"]
    assert db.scalar(select(AuditLog).where(AuditLog.action == "ENTITY_ASSOCIATION_REVIEWED")) is not None

    denied = client.patch(f"/api/entities/{entity['id']}/incidents/{incident.id}/review",
        headers=actors["headers"]["officer"], json={"association_status": "Cleared", "reason": "Not authorized"})
    assert denied.status_code == 403


def test_entity_duplicate_identifier_is_rejected(client, actors):
    body = {"entity_type": "Individual", "full_name": "UAT Synthetic Person 102", "email": "person102@uat.invalid"}
    first = client.post("/api/entities", headers=actors["headers"]["officer"], json=body)
    assert first.status_code == 201
    second = client.post("/api/entities", headers=actors["headers"]["officer"], json=body)
    assert second.status_code == 409

    same_name_different_identifier = client.post("/api/entities", headers=actors["headers"]["officer"], json={
        "entity_type": "Individual", "full_name": "UAT Synthetic Person 102", "email": "different102@uat.invalid",
    })
    assert same_name_different_identifier.status_code == 201, same_name_different_identifier.text
    name_matches = client.post("/api/entities/search", headers=actors["headers"]["officer"], json={
        "value": "UAT Synthetic Person 102",
    })
    assert name_matches.status_code == 200 and len(name_matches.json()["items"]) == 2


def test_entity_can_be_reused_across_incidents_and_linking_is_authorized(client, actors, db):
    officer = actors["users"]["officer"]
    first = add_incident(db, officer, ref="EFM-ENT-LINK-301", when=date(2026, 6, 1),
                         fraud_type="Social Engineering Fraud", status="Submitted")
    second = add_incident(db, officer, ref="EFM-ENT-LINK-302", when=date(2026, 7, 1),
                          fraud_type="Card Linkage Change", status="Submitted")
    created = client.post("/api/entities", headers=actors["headers"]["officer"], json={
        "entity_type": "Individual", "full_name": "Synthetic Reusable Entity 301",
        "identification_reference": "SYN-UAT-ID-301", "incident_id": str(first.id),
        "source": "Synthetic incident record",
    })
    assert created.status_code == 201, created.text
    entity_id = created.json()["id"]
    entity_ref = created.json()["entity_ref"]

    linked = client.post(f"/api/entities/{entity_id}/incidents/{second.id}",
                         headers=actors["headers"]["officer"], json={"source": "Synthetic incident record"})
    assert linked.status_code == 201, linked.text
    assert {row["incident_ref"] for row in linked.json()["associations"]} == {first.incident_ref, second.incident_ref}
    officer_detail = client.get(f"/api/incidents/{second.id}", headers=actors["headers"]["officer"])
    assert officer_detail.status_code == 200, officer_detail.text
    officer_association = officer_detail.json()["associated_entities"][0]
    assert officer_association["entity_ref"] == entity_ref
    assert officer_association["entity_type"] == "Individual"
    assert officer_association["full_name"] == "Synthetic Reusable Entity 301"
    assert officer_association["full_name_restricted"] is False
    assert officer_association["association_status"] == "Reported"

    manager_detail = client.get(f"/api/incidents/{second.id}", headers=actors["headers"]["manager"])
    assert manager_detail.status_code == 200, manager_detail.text
    manager_association = manager_detail.json()["associated_entities"][0]
    assert manager_association["entity_ref"] == entity_ref
    assert manager_association["full_name"] is None
    assert manager_association["full_name_restricted"] is True

    sensitive_view = db.scalar(select(AuditLog).where(
        AuditLog.action == "ENTITY_SENSITIVE_VIEWED", AuditLog.record_ref == entity_ref,
    ))
    assert sensitive_view is not None
    assert "Synthetic Reusable Entity 301" not in (sensitive_view.details or "")
    assert client.post(f"/api/entities/{entity_id}/incidents/{second.id}",
                       headers=actors["headers"]["officer"], json={"source": "Duplicate link"}).status_code == 409
    assert client.post(f"/api/entities/{entity_id}/incidents/{first.id}",
                       headers=actors["headers"]["manager"], json={"source": "Unauthorized link"}).status_code == 403


def test_incident_specific_entity_role_unknown_party_and_audited_correction(client, actors, db):
    officer = actors["headers"]["officer"]
    incident = add_incident(db, actors["users"]["officer"], ref="EFM-UNKNOWN-PARTY-501", when=date(2026, 10, 5),
                            fraud_type="Social Engineering Fraud", status="Submitted")
    unknown = client.post("/api/entities", headers=officer, json={
        "entity_type": "Unknown", "incident_id": str(incident.id), "association_role": "Unidentified suspected perpetrator",
        "source": "Synthetic incident report",
    })
    assert unknown.status_code == 201, unknown.text
    entity_id = unknown.json()["id"]
    assert unknown.json()["entity_type"] == "Unknown"
    assert unknown.json()["associations"][0]["role"] == "Unidentified suspected perpetrator"

    incident_detail = client.get(f"/api/incidents/{incident.id}", headers=officer)
    assert incident_detail.status_code == 200, incident_detail.text
    assert incident_detail.json()["associated_entities"][0]["role"] == "Unidentified suspected perpetrator"

    organization = client.post("/api/entities", headers=officer, json={
        "entity_type": "Organization", "full_name": "Synthetic UAT Beneficiary Organization 501",
        "incident_id": str(incident.id), "association_role": "Reported beneficiary", "source": "Synthetic incident report",
    })
    assert organization.status_code == 201, organization.text
    relations = client.get(f"/api/incidents/{incident.id}", headers=officer).json()["associated_entities"]
    assert len(relations) == 2
    assert {item["role"] for item in relations} == {"Unidentified suspected perpetrator", "Reported beneficiary"}

    corrected = client.patch(f"/api/entities/{entity_id}/incidents/{incident.id}", headers=officer, json={
        "role": "Possible intermediary", "reason": "Synthetic review clarified reported involvement",
    })
    assert corrected.status_code == 200, corrected.text
    association = corrected.json()["associations"][0]
    assert association["role"] == "Possible intermediary"
    assert association["association_status"] == "Reported"
    assert [event["new_status"] for event in association["history"]] == ["Reported"]
    relations = client.get(f"/api/incidents/{incident.id}", headers=officer).json()["associated_entities"]
    assert any(item["role"] == "Possible intermediary" for item in relations)

    audit = db.scalar(select(AuditLog).where(AuditLog.action == "ENTITY_INCIDENT_ROLE_UPDATED"))
    assert audit is not None
    assert audit.previous_value == {"incident_ref": incident.incident_ref, "role": "Unidentified suspected perpetrator"}
    assert audit.new_value == {"incident_ref": incident.incident_ref, "role": "Possible intermediary"}

    denied = client.patch(f"/api/entities/{entity_id}/incidents/{incident.id}", headers=actors["headers"]["manager"], json={
        "role": "Unauthorized edit", "reason": "Synthetic unauthorized role update",
    })
    assert denied.status_code == 403


def test_indicator_reuse_normalization_relationships_and_detail_masking(client, actors, db):
    officer = actors["users"]["officer"]
    first = add_incident(db, officer, ref="EFM-IND-LINK-301", when=date(2026, 8, 1),
                         fraud_type="Social Engineering Fraud", status="Submitted")
    second = add_incident(db, officer, ref="EFM-IND-LINK-302", when=date(2026, 9, 1),
                          fraud_type="Card Linkage Change", status="Submitted")
    first_link = client.post("/api/indicators", headers=actors["headers"]["officer"], json={
        "indicator_type": "Beneficiary Account", "value": "SYN UAT ACCOUNT 301", "incident_ids": [str(first.id)],
    })
    assert first_link.status_code == 201, first_link.text
    second_link = client.post("/api/indicators", headers=actors["headers"]["officer"], json={
        "indicator_type": "Beneficiary Account", "value": "synuataccount301", "incident_ids": [str(second.id)],
    })
    assert second_link.status_code == 201, second_link.text
    assert db.query(HistoricalIndicator).count() == 1

    detail_officer = client.get(f"/api/incidents/{first.id}", headers=actors["headers"]["officer"])
    assert detail_officer.status_code == 200
    assert detail_officer.json()["associated_indicators"][0]["value"] == "[restricted]"
    assert detail_officer.json()["related_historical_incidents"][0]["incident_ref"] == second.incident_ref
    detail_supervisor = client.get(f"/api/incidents/{first.id}", headers=actors["headers"]["supervisor"])
    assert detail_supervisor.json()["associated_indicators"][0]["value"] == "SYN UAT ACCOUNT 301"
    assert db.scalar(select(AuditLog).where(AuditLog.action == "INCIDENT_INDICATORS_VIEWED")) is not None
    assert client.post("/api/indicators", headers=actors["headers"]["manager"], json={
        "indicator_type": "Beneficiary Account", "value": "NEW-SYNTHETIC-INDICATOR", "incident_ids": [str(first.id)],
    }).status_code == 403

    # A like value with a different indicator type remains a distinct historical record.
    separate_type = client.post("/api/indicators", headers=actors["headers"]["officer"], json={
        "indicator_type": "Bank Account", "value": "SYN UAT ACCOUNT 301", "incident_ids": [str(first.id)],
    })
    assert separate_type.status_code == 201
    assert db.query(HistoricalIndicator).count() == 2


def test_entity_indicator_direct_link_is_reusable_audited_and_permission_checked(client, actors, db):
    officer = actors["users"]["officer"]
    first = add_incident(db, officer, ref="EFM-DIR-LINK-401", when=date(2026, 10, 2),
                         fraud_type="Social Engineering Fraud", status="Submitted")
    second = add_incident(db, officer, ref="EFM-DIR-LINK-402", when=date(2026, 10, 3),
                          fraud_type="Card Linkage Change", status="Submitted")
    entity = client.post("/api/entities", headers=actors["headers"]["officer"], json={
        "entity_type": "Organization", "full_name": "Synthetic Reusable Organization 401",
        "identification_reference": "SYN-UAT-ORG-401", "incident_id": str(second.id),
        "source": "Synthetic historical record",
    })
    assert entity.status_code == 201, entity.text
    indicator = client.post("/api/indicators", headers=actors["headers"]["officer"], json={
        "indicator_type": "Beneficiary Account", "value": "SYN-UAT-REUSABLE-401", "incident_ids": [str(first.id)],
    })
    assert indicator.status_code == 201, indicator.text

    created_with_profile = client.post("/api/indicators", headers=actors["headers"]["officer"], json={
        "indicator_type": "Telephone Number", "value": "+999000000401", "entity_ids": [entity.json()["id"]],
    })
    assert created_with_profile.status_code == 201, created_with_profile.text
    created_audit = db.scalar(select(AuditLog).where(AuditLog.action == "INDICATOR_CREATED",
        AuditLog.record_ref == created_with_profile.json()["id"]))
    assert created_audit is not None and entity.json()["entity_ref"] in created_audit.new_value["entity_refs"]
    assert "+999000000401" not in str(created_audit.new_value)

    linked = client.post(f"/api/indicators/{indicator.json()['id']}/entities/{entity.json()['id']}",
                         headers=actors["headers"]["officer"])
    assert linked.status_code == 201, linked.text
    duplicate = client.post(f"/api/indicators/{indicator.json()['id']}/entities/{entity.json()['id']}",
                            headers=actors["headers"]["officer"])
    assert duplicate.status_code == 409

    entity_detail = client.get(f"/api/entities/{entity.json()['id']}", headers=actors["headers"]["officer"])
    assert entity_detail.status_code == 200
    # The profile has one indicator linked directly to it and a second indicator
    # linked to its incident. Both relationships are intentionally reusable and
    # visible from the profile; neither establishes ownership or wrongdoing.
    assert {(row["indicator_id"], row["indicator_type"], row["value"])
            for row in entity_detail.json()["associated_indicators"]} == {
        (indicator.json()["id"], "Beneficiary Account", "[restricted]"),
        (created_with_profile.json()["id"], "Telephone Number", "[restricted]"),
    }
    indicator_detail = client.get(f"/api/indicators/{indicator.json()['id']}", headers=actors["headers"]["officer"])
    assert indicator_detail.status_code == 200
    assert indicator_detail.json()["entities"][0]["id"] == entity.json()["id"]
    assert {row["incident_ref"] for row in indicator_detail.json()["incident_links"]} == {
        first.incident_ref, second.incident_ref,
    }
    assert "Through linked person or organization" in next(
        row["relationship_sources"] for row in indicator_detail.json()["incident_links"]
        if row["incident_ref"] == second.incident_ref
    )

    audit = db.scalar(select(AuditLog).where(AuditLog.action == "ENTITY_INDICATOR_ASSOCIATED"))
    assert audit is not None and audit.user_id == officer.id
    assert "SYN-UAT-REUSABLE-401" not in str(audit.new_value)
    assert client.post(f"/api/indicators/{indicator.json()['id']}/entities/{entity.json()['id']}",
                       headers=actors["headers"]["manager"]).status_code == 403


def test_incident_relationships_are_optional_and_admin_oversight_is_redacted(client, actors, db):
    officer = actors["users"]["officer"]
    incident = add_incident(db, officer, ref="EFM-REL-LINK-301", when=date(2026, 10, 1),
                             fraud_type="Social Engineering Fraud", status="Submitted")
    officer_detail = client.get(f"/api/incidents/{incident.id}", headers=actors["headers"]["officer"])
    assert officer_detail.status_code == 200
    assert officer_detail.json()["associated_entities"] == []
    assert officer_detail.json()["associated_indicators"] == []
    assert officer_detail.json()["related_historical_incidents"] == []
    admin_detail = client.get(f"/api/incidents/{incident.id}", headers=actors["headers"]["admin"])
    assert admin_detail.status_code == 200
    assert admin_detail.json()["associated_entities"] == []
    assert admin_detail.json()["associated_indicators"] == []
    assert admin_detail.json()["related_historical_incidents"] == []


def test_victim_encryption_duplicate_search_and_incident_finances(client, actors, db):
    officer = actors["users"]["officer"]
    etb = add_incident(db, officer, ref="EFM-VIC-UAT-001", when=date(2026, 2, 1),
                       fraud_type="Social Engineering Fraud", status="Submitted", loss="900", recovered="100")
    usd = add_incident(db, officer, ref="EFM-VIC-UAT-002", when=date(2026, 3, 1),
                       fraud_type="Card Linkage Change", status="Submitted", loss="500", recovered="50")
    usd_financial = db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == usd.id))
    usd_financial.currency = "USD"
    db.commit()

    body = {"full_name": "UAT Synthetic Victim 101", "customer_reference": "SYN-UAT-CUST-101",
            "account_reference": "SYN-UAT-ACCT-101", "telephone_number": "+999000000201"}
    created = client.post("/api/victims", headers=actors["headers"]["officer"], json=body)
    assert created.status_code == 201, created.text
    victim = created.json()
    assert victim["full_name"] == "[restricted]"
    stored = db.get(Victim, UUID(victim["id"]))
    assert b"UAT Synthetic Victim 101" not in stored.full_name_encrypted
    assert stored.customer_reference is None

    assert client.post("/api/victims", headers=actors["headers"]["officer"], json=body).status_code == 409
    for incident in (etb, usd):
        linked = client.post(f"/api/victims/{victim['id']}/incidents/{incident.id}",
                             headers=actors["headers"]["officer"])
        assert linked.status_code == 201, linked.text

    exact = client.post("/api/victims/search", headers=actors["headers"]["supervisor"], json={"value": "SYN-UAT-CUST-101"})
    assert exact.status_code == 200, exact.text
    assert exact.json()["items"][0]["full_name"] == "UAT Synthetic Victim 101"
    sensitive_search_audit = db.scalar(select(AuditLog).where(
        AuditLog.action == "VICTIM_SENSITIVE_SEARCH_RESULT_VIEWED",
        AuditLog.record_ref == victim["victim_ref"],
    ))
    assert sensitive_search_audit is not None
    assert "SYN-UAT-CUST-101" not in str(sensitive_search_audit.new_value)
    assert "SYN-UAT-CUST-101" not in (sensitive_search_audit.details or "")
    assert {row["currency"] for row in exact.json()["items"][0]["links"]} == {"ETB", "USD"}
    assert Decimal(exact.json()["items"][0]["links"][0]["net_loss"]) in {Decimal("800.00"), Decimal("450.00")}

    changed = client.patch(f"/api/victims/{victim['id']}", headers=actors["headers"]["supervisor"], json={
        "full_name": "UAT Synthetic Victim 101 Corrected", "reason": "Synthetic UAT spelling correction",
    })
    assert changed.status_code == 200, changed.text
    assert changed.json()["full_name"].endswith("Corrected")
    assert client.get(f"/api/victims/{victim['id']}", headers=actors["headers"]["admin"]).status_code == 403

    # Manager and officer profile responses remain masked; full details require the
    # explicit sensitive-view permission regardless of navigation path.
    officer_profile = client.get(f"/api/victims/{victim['id']}", headers=actors["headers"]["officer"])
    manager_profile = client.get(f"/api/victims/{victim['id']}", headers=actors["headers"]["manager"])
    assert officer_profile.status_code == manager_profile.status_code == 200
    assert officer_profile.json()["full_name"] == manager_profile.json()["full_name"] == "[restricted]"
    assert client.get(f"/api/victims/{victim['id']}", headers=actors["headers"]["readonly"]).status_code == 403


def test_incident_victim_workflow_is_optional_audited_and_permission_scoped(client, actors, db):
    officer = actors["users"]["officer"]
    incident = add_incident(db, officer, ref="EFM-VIC-LINK-UAT-301", when=date(2026, 11, 1),
                             fraud_type="Social Engineering Fraud", status="Submitted", severity="Medium")

    # Incidents do not require victim links, and oversight users receive no victim relationship data.
    officer_detail = client.get(f"/api/incidents/{incident.id}", headers=actors["headers"]["officer"])
    assert officer_detail.status_code == 200
    assert officer_detail.json()["associated_victims"] == []
    assert officer_detail.json()["victim_association_history"] == []
    admin_detail = client.get(f"/api/incidents/{incident.id}", headers=actors["headers"]["admin"])
    assert admin_detail.status_code == 200
    assert admin_detail.json()["associated_victims"] == []

    # An authorized officer can create and associate in one request. Stored PII remains encrypted.
    created = client.post("/api/victims", headers=actors["headers"]["officer"], json={
        "full_name": "Synthetic Incident Victim 301", "customer_reference": "SYN-UAT-CUST-301",
        "incident_id": str(incident.id),
    })
    assert created.status_code == 201, created.text
    victim = created.json()
    assert victim["full_name"] == "[restricted]"
    stored = db.get(Victim, UUID(victim["id"]))
    assert b"Synthetic Incident Victim 301" not in stored.full_name_encrypted

    # Repeated linking is rejected; supervisors can see the profile through the incident with permission.
    assert client.post(f"/api/victims/{victim['id']}/incidents/{incident.id}",
                       headers=actors["headers"]["officer"]).status_code == 409
    supervisor_detail = client.get(f"/api/incidents/{incident.id}", headers=actors["headers"]["supervisor"])
    assert supervisor_detail.status_code == 200
    assert supervisor_detail.json()["associated_victims"][0]["full_name"] == "Synthetic Incident Victim 301"
    assert supervisor_detail.json()["victim_association_history"][0]["action"] == "Linked"
    victim_view_audit = db.scalar(select(AuditLog).where(
        AuditLog.action == "VICTIM_SENSITIVE_VIEWED", AuditLog.record_ref == victim["victim_ref"],
        AuditLog.details == f"Sensitive victim fields viewed through incident {incident.incident_ref}",
    ))
    assert victim_view_audit is not None
    assert "Synthetic Incident Victim 301" not in str(victim_view_audit.new_value)

    # A manager has masked victim viewing; administrator has no victim access; officer cannot unlink.
    manager_detail = client.get(f"/api/incidents/{incident.id}", headers=actors["headers"]["manager"])
    assert manager_detail.json()["associated_victims"][0]["full_name"] == "[restricted]"
    assert client.delete(f"/api/victims/{victim['id']}/incidents/{incident.id}",
                         headers=actors["headers"]["officer"]).status_code == 403
    assert client.delete(f"/api/victims/{victim['id']}/incidents/{incident.id}",
                         headers=actors["headers"]["manager"]).status_code == 403
    assert client.get(f"/api/victims/{victim['id']}", headers=actors["headers"]["admin"]).status_code == 403

    removed = client.delete(f"/api/victims/{victim['id']}/incidents/{incident.id}",
                            headers=actors["headers"]["supervisor"])
    assert removed.status_code == 204
    final_detail = client.get(f"/api/incidents/{incident.id}", headers=actors["headers"]["supervisor"])
    assert final_detail.json()["associated_victims"] == []
    assert {row["action"] for row in final_detail.json()["victim_association_history"]} == {"Linked", "Unlinked"}
    assert db.scalar(select(AuditLog).where(AuditLog.action == "VICTIM_INCIDENT_ASSOCIATED")) is not None
    assert db.scalar(select(AuditLog).where(AuditLog.action == "VICTIM_INCIDENT_UNLINKED")) is not None


def test_victim_creation_with_invalid_incident_is_atomic(client, actors, db):
    before = db.query(Victim).count()
    response = client.post("/api/victims", headers=actors["headers"]["officer"], json={
        "full_name": "Synthetic Orphan Victim 302", "customer_reference": "SYN-UAT-CUST-302",
        "incident_id": "00000000-0000-0000-0000-000000000000",
    })
    assert response.status_code == 404
    assert db.query(Victim).count() == before


def test_victim_detail_preserves_missing_linked_incident_financial_values(client, actors, db):
    officer = actors["users"]["officer"]
    incident = add_incident(db, officer, ref="EFM-VIC-UAT-NULL-FIN-001", when=date(2026, 6, 1),
                            fraud_type="Social Engineering Fraud", status="Submitted")
    financial = db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == incident.id))
    financial.total_exposure = None
    financial.actual_loss = None
    financial.recovered_amount = None
    db.commit()

    created = client.post("/api/victims", headers=actors["headers"]["officer"], json={
        "full_name": "Synthetic Missing Financial Victim",
        "customer_reference": "SYN-UAT-CUST-NULL-001",
        "incident_id": str(incident.id),
    })
    assert created.status_code == 201, created.text
    detail = client.get(f"/api/victims/{created.json()['id']}", headers=actors["headers"]["officer"])
    assert detail.status_code == 200, detail.text
    link = detail.json()["links"][0]
    assert link["reported_exposure"] is None
    assert link["actual_loss"] is None
    assert link["recovered_amount"] is None
    assert link["net_loss"] is None


def test_indicator_search_is_exact_masked_and_currency_grouped(client, actors, db):
    officer = actors["users"]["officer"]
    first = add_incident(db, officer, ref="EFM-IND-UAT-001", when=date(2026, 4, 1),
                         fraud_type="Social Engineering Fraud", status="Submitted", exposure="1000", loss="800", recovered="100")
    second = add_incident(db, officer, ref="EFM-IND-UAT-002", when=date(2026, 5, 1),
                          fraud_type="Card Linkage Change", status="Submitted", exposure="300", loss="250", recovered="0")
    second_financial = db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == second.id))
    second_financial.currency = "USD"
    db.commit()
    body = {"indicator_type": "Beneficiary Account", "value": "SYN-UAT-BENEFICIARY-201",
            "incident_ids": [str(first.id), str(second.id)]}
    created = client.post("/api/indicators", headers=actors["headers"]["officer"], json=body)
    assert created.status_code == 201, created.text
    assert client.get("/api/indicators", headers=actors["headers"]["officer"]).status_code == 405

    search_body = {"indicator_type": "Beneficiary Account", "value": body["value"]}
    masked = client.post("/api/indicators/search", headers=actors["headers"]["officer"], json=search_body)
    assert masked.status_code == 200, masked.text
    assert masked.json()["value"] == "[restricted]"
    assert set(masked.json()["incident_refs"]) == {"EFM-IND-UAT-001", "EFM-IND-UAT-002"}
    assert {row["currency"] for row in masked.json()["financial_exposure_by_currency"]} == {"ETB", "USD"}
    assert masked.json()["incident_count"] == 2
    indicator_id = created.json()["id"]
    profile = client.get(f"/api/indicators/{indicator_id}", headers=actors["headers"]["officer"])
    assert profile.status_code == 200
    assert profile.json()["value"] == "[restricted]"
    assert {item["incident_ref"] for item in profile.json()["incident_links"]} == {"EFM-IND-UAT-001", "EFM-IND-UAT-002"}
    assert all("Direct incident link" in item["relationship_sources"] for item in profile.json()["incident_links"])

    revealed = client.post("/api/indicators/search", headers=actors["headers"]["supervisor"], json=search_body)
    assert revealed.status_code == 200
    assert revealed.json()["value"] == body["value"]
    assert client.post("/api/indicators/search", headers=actors["headers"]["readonly"], json=search_body).status_code == 403
    assert client.post("/api/indicators/search", headers=actors["headers"]["admin"], json=search_body).status_code == 403
    assert client.get(f"/api/indicators/{indicator_id}", headers=actors["headers"]["admin"]).status_code == 403
    assert db.scalar(select(HistoricalIndicator).where(HistoricalIndicator.lookup_hmac.is_not(None))) is not None
    assert db.scalar(select(AuditLog).where(AuditLog.action == "INDICATOR_SEARCHED")) is not None


def test_victim_create_fails_safely_when_sensitive_protection_key_is_unavailable(client, actors, db, monkeypatch):
    before = db.query(Victim).count()
    for encryption_key, hmac_key in (("", "synthetic-test-hmac-key-material-123456"),
                                     ("synthetic-test-encryption-key-material-123456", "")):
        monkeypatch.setattr(field_crypto, "get_settings", lambda: SimpleNamespace(
            field_encryption_key=encryption_key, hmac_lookup_key=hmac_key,
        ))
        response = client.post("/api/victims", headers=actors["headers"]["officer"], json={
            "full_name": "Synthetic Protected Victim",
            "telephone_number": "+999000000777",
        })
        assert response.status_code == 503
        assert response.json() == {"detail": "Sensitive data protection is unavailable"}
        assert "synthetic-test-" not in response.text
        assert db.query(Victim).count() == before


def test_victim_profile_shows_linked_indicators_with_existing_reveal_permissions(client, actors, db):
    created = client.post("/api/victims", headers=actors["headers"]["officer"], json={
        "full_name": "Synthetic Indicator-Linked Victim",
        "account_reference": "SYN-UAT-VICTIM-IND-901",
    })
    assert created.status_code == 201, created.text
    victim_id = created.json()["id"]
    indicator = client.post("/api/indicators", headers=actors["headers"]["officer"], json={
        "indicator_type": "Bank Account", "value": "SYN-UAT-VICTIM-IND-901", "victim_ids": [victim_id],
    })
    assert indicator.status_code == 201, indicator.text

    manager_detail = client.get(f"/api/victims/{victim_id}", headers=actors["headers"]["manager"])
    assert manager_detail.status_code == 200, manager_detail.text
    assert manager_detail.json()["associated_indicators"] == [{
        "indicator_id": indicator.json()["id"], "indicator_type": "Bank Account", "value": "[restricted]",
    }]

    officer_detail = client.get(f"/api/victims/{victim_id}", headers=actors["headers"]["officer"])
    assert officer_detail.status_code == 200, officer_detail.text
    assert officer_detail.json()["associated_indicators"][0]["value"] == "[restricted]"

    supervisor_detail = client.get(f"/api/victims/{victim_id}", headers=actors["headers"]["supervisor"])
    assert supervisor_detail.status_code == 200, supervisor_detail.text
    assert supervisor_detail.json()["associated_indicators"][0]["value"] == "SYN-UAT-VICTIM-IND-901"
    assert db.scalar(select(AuditLog).where(
        AuditLog.action == "VICTIM_INDICATORS_VIEWED", AuditLog.record_ref == created.json()["victim_ref"],
    )) is not None

    denied = client.get(f"/api/victims/{victim_id}", headers=actors["headers"]["readonly"])
    assert denied.status_code == 403
