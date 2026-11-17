"""Historical exact-match indicator storage and search; no monitoring or blocking actions."""
import uuid
from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Entity, EntityIdentifier, EntityIndicator, FinancialImpact, HistoricalIndicator, Incident, IncidentEntity,
    IncidentIndicator, IncidentVictim, Victim, VictimIndicator,
)
from app.schemas.intelligence import IndicatorCreate, IndicatorSearchResult
from app.services.audit import record_audit
from app.services.field_crypto import decrypt_field, encrypt_field, lookup_hmac


def create_indicator(db: Session, data: IndicatorCreate, actor_id: uuid.UUID) -> HistoricalIndicator:
    if not data.value.strip():
        raise HTTPException(422, "Indicator value cannot be blank")
    digest = lookup_hmac(data.indicator_type, data.value)
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(digest, 0))))
    indicator = db.scalar(select(HistoricalIndicator).where(
        HistoricalIndicator.indicator_type == data.indicator_type,
        HistoricalIndicator.lookup_hmac == digest,
    ))
    created = indicator is None
    if indicator is None:
        indicator = HistoricalIndicator(indicator_type=data.indicator_type, value_encrypted=encrypt_field(data.value.strip()),
            lookup_hmac=digest, created_by_id=actor_id)
        db.add(indicator)
        db.flush()

    incident_ids = set(data.incident_ids)
    linked_entity_refs: list[str] = []
    if data.entity_ids:
        for entity_id in set(data.entity_ids):
            entity = db.get(Entity, entity_id)
            if entity is None:
                raise HTTPException(404, "Entity not found")
            if db.get(EntityIndicator, (entity_id, indicator.id)) is None:
                db.add(EntityIndicator(entity_id=entity_id, indicator_id=indicator.id))
                linked_entity_refs.append(entity.entity_ref)
            incident_ids.update(db.scalars(select(IncidentEntity.incident_id).where(IncidentEntity.entity_id == entity_id)))
    if data.victim_ids:
        for victim_id in data.victim_ids:
            if db.get(Victim, victim_id) is None:
                raise HTTPException(404, "Victim not found")
            db.merge(VictimIndicator(victim_id=victim_id, indicator_id=indicator.id))
            incident_ids.update(db.scalars(select(IncidentVictim.incident_id).where(IncidentVictim.victim_id == victim_id)))
    observed = []
    for incident_id in incident_ids:
        incident = db.get(Incident, incident_id)
        if incident is None:
            raise HTTPException(404, "Incident not found")
        observed.append(incident.date_detected or incident.incident_date)
        pair = db.get(IncidentIndicator, (incident_id, indicator.id))
        if pair is None:
            db.add(IncidentIndicator(incident_id=incident_id, indicator_id=indicator.id, role=data.role,
                                     created_by_id=actor_id))
    if observed:
        first, last = min(observed), max(observed)
        indicator.first_observed_date = min(indicator.first_observed_date, first) if indicator.first_observed_date else first
        indicator.last_observed_date = max(indicator.last_observed_date, last) if indicator.last_observed_date else last
    record_audit(db, user_id=actor_id, action="INDICATOR_CREATED" if created else "INDICATOR_ASSOCIATED",
        record_type="historical_indicator", record_ref=str(indicator.id),
        new_value={"indicator_type": data.indicator_type, "incident_count": len(incident_ids),
                   "entity_count": len(linked_entity_refs), "entity_refs": sorted(linked_entity_refs),
                   "victim_count": len(data.victim_ids)})
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Indicator or association already exists; retry the request") from exc
    return indicator


def link_entity_indicator(db: Session, indicator_id: uuid.UUID, entity_id: uuid.UUID, actor_id: uuid.UUID) -> None:
    indicator = db.get(HistoricalIndicator, indicator_id)
    entity = db.get(Entity, entity_id)
    if indicator is None or entity is None:
        raise HTTPException(404, "Indicator or entity profile not found")
    if db.get(EntityIndicator, (entity_id, indicator_id)) is not None:
        raise HTTPException(409, "This indicator is already associated with the profile")
    db.add(EntityIndicator(entity_id=entity_id, indicator_id=indicator_id))
    record_audit(db, user_id=actor_id, action="ENTITY_INDICATOR_ASSOCIATED", record_type="entity_indicator",
        record_ref=f"{entity.entity_ref}:{indicator.id}",
        new_value={"entity_ref": entity.entity_ref, "indicator_id": str(indicator.id),
                   "indicator_type": indicator.indicator_type},
        details="Explicit association of a reusable historical indicator with a person or organization profile")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "The indicator is already associated with this profile") from exc


def search_indicator(db: Session, kind: str, value: str, *, reveal: bool, include_entities: bool,
                     include_victims: bool, actor_id: uuid.UUID) -> IndicatorSearchResult:
    digest = lookup_hmac(kind, value)
    indicator = db.scalar(select(HistoricalIndicator).where(
        HistoricalIndicator.indicator_type == kind, HistoricalIndicator.lookup_hmac == digest,
    ))
    entity_identifiers = list(db.scalars(select(EntityIdentifier).where(
        EntityIdentifier.identifier_type == kind, EntityIdentifier.lookup_hmac == digest))) if include_entities else []
    victim_match = {
        "Bank Account": Victim.account_reference_hmac,
        "Telephone Number": Victim.phone_hmac,
        "Email Address": Victim.email_hmac,
    }.get(kind)
    victim_rows = list(db.scalars(select(Victim).where(victim_match == digest))) if include_victims and victim_match is not None else []
    if indicator is None and not entity_identifiers and not victim_rows:
        record_audit(db, user_id=actor_id, action="INDICATOR_SEARCHED", record_type="historical_indicator",
                     details=f"No-match exact lookup; type={kind}")
        db.commit()
        return IndicatorSearchResult(found=False, indicator_type=kind,
            indicator_id=None, value=None, incident_count=0, incident_refs=[],
            incident_links=[], victim_profiles=[],
            first_observed_date=None, last_observed_date=None, entities=[], victims=[], related_indicators=[],
            financial_exposure_by_currency=[])

    incident_ids: set[uuid.UUID] = set()
    relationship_sources: dict[uuid.UUID, set[str]] = defaultdict(set)
    if indicator:
        direct_links = db.execute(select(IncidentIndicator.incident_id).where(
            IncidentIndicator.indicator_id == indicator.id)).all()
        for (incident_id,) in direct_links:
            incident_ids.add(incident_id)
            relationship_sources[incident_id].add("Direct incident link")
    entity_ids = set(db.scalars(select(EntityIndicator.entity_id).where(
        EntityIndicator.indicator_id == indicator.id))) if indicator and include_entities else set()
    entity_ids.update(row.entity_id for row in entity_identifiers)
    victim_ids = set(db.scalars(select(VictimIndicator.victim_id).where(
        VictimIndicator.indicator_id == indicator.id))) if indicator and include_victims else set()
    victim_ids.update(v.id for v in victim_rows)
    if entity_ids:
        for (incident_id,) in db.execute(select(IncidentEntity.incident_id).where(IncidentEntity.entity_id.in_(entity_ids))):
            incident_ids.add(incident_id)
            relationship_sources[incident_id].add("Through linked person or organization")
    if victim_ids:
        for (incident_id,) in db.execute(select(IncidentVictim.incident_id).where(IncidentVictim.victim_id.in_(victim_ids))):
            incident_ids.add(incident_id)
            relationship_sources[incident_id].add("Through linked victim")
    incidents = list(db.execute(select(Incident.id, Incident.incident_ref, func.coalesce(Incident.date_detected, Incident.incident_date))
        .where(Incident.id.in_(incident_ids)).order_by(Incident.incident_ref))) if incident_ids else []
    dates = [row[2] for row in incidents]
    financial = db.execute(select(FinancialImpact.currency, func.sum(FinancialImpact.total_exposure).filter(FinancialImpact.currency.is_not(None)))
        .where(FinancialImpact.incident_id.in_(incident_ids)).group_by(FinancialImpact.currency)
        .order_by(FinancialImpact.currency)).all() if incident_ids else []
    entities = db.scalars(select(Entity).where(Entity.id.in_(entity_ids)).order_by(Entity.entity_ref)).all() if include_entities and entity_ids else []
    victim_profiles = db.execute(select(Victim.id, Victim.victim_ref).where(Victim.id.in_(victim_ids)).order_by(Victim.victim_ref)).all() if include_victims and victim_ids else []
    related_ids = set()
    if incident_ids:
        related_ids.update(db.scalars(select(IncidentIndicator.indicator_id).where(IncidentIndicator.incident_id.in_(incident_ids))))
    if include_entities and entity_ids:
        related_ids.update(db.scalars(select(EntityIndicator.indicator_id).where(EntityIndicator.entity_id.in_(entity_ids))))
    if include_victims and victim_ids:
        related_ids.update(db.scalars(select(VictimIndicator.indicator_id).where(VictimIndicator.victim_id.in_(victim_ids))))
    related_query = select(HistoricalIndicator).where(HistoricalIndicator.id.in_(related_ids)).order_by(HistoricalIndicator.indicator_type).limit(50) if related_ids else None
    if related_query is not None and indicator is not None:
        related_query = related_query.where(HistoricalIndicator.id != indicator.id)
    related = db.scalars(related_query).all() if related_query is not None else []
    record_audit(db, user_id=actor_id, action="INDICATOR_SEARCHED", record_type="historical_indicator",
        record_ref=str(indicator.id) if indicator else None, details=f"Exact lookup; type={kind}")
    db.commit()
    encrypted_value = indicator.value_encrypted if indicator else (entity_identifiers[0].value_encrypted if entity_identifiers else None)
    if encrypted_value is None and victim_rows:
        encrypted_value = {"Bank Account": victim_rows[0].account_reference_encrypted,
                           "Telephone Number": victim_rows[0].phone_encrypted,
                           "Email Address": victim_rows[0].email_encrypted}.get(kind)
    raw = decrypt_field(encrypted_value) if reveal and indicator is not None and encrypted_value else None
    return IndicatorSearchResult(found=True, indicator_id=indicator.id if indicator else None, indicator_type=kind,
        value=raw if raw is not None else "[restricted]", incident_count=len(incidents),
        incident_refs=[row[1] for row in incidents], first_observed_date=min(dates) if dates else (indicator.first_observed_date if indicator else None),
        incident_links=[{"id": str(row[0]), "incident_ref": row[1],
                          "relationship_sources": sorted(relationship_sources.get(row[0], set()))} for row in incidents],
        last_observed_date=max(dates) if dates else (indicator.last_observed_date if indicator else None),
        entities=[{"id": str(entity.id), "entity_ref": entity.entity_ref, "entity_type": entity.entity_type} for entity in entities],
        victims=[ref for _, ref in victim_profiles],
        victim_profiles=[{"id": str(victim_id), "victim_ref": ref} for victim_id, ref in victim_profiles],
        related_indicators=[{"id": x.id, "indicator_type": x.indicator_type,
             "value": decrypt_field(x.value_encrypted) if reveal else "[restricted]"} for x in related],
        financial_exposure_by_currency=[{"currency": currency, "total_exposure": format(amount, ".2f") if amount is not None else None} for currency, amount in financial])


def get_indicator(db: Session, indicator_id: uuid.UUID, *, reveal: bool, include_entities: bool,
                  include_victims: bool, actor_id: uuid.UUID):
    indicator = db.get(HistoricalIndicator, indicator_id)
    if indicator is None:
        raise HTTPException(404, "Historical indicator not found")
    # The decrypted value is used only for the existing exact HMAC lookup and is not logged or returned unless reveal is authorized.
    value = decrypt_field(indicator.value_encrypted)
    if value is None:
        raise HTTPException(404, "Historical indicator not found")
    return search_indicator(db, indicator.indicator_type, value, reveal=reveal, include_entities=include_entities,
                            include_victims=include_victims, actor_id=actor_id)
