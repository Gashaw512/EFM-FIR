"""Entity profiles and reviewable incident relationships."""
import uuid
from collections import defaultdict
from datetime import date

from fastapi import HTTPException
from sqlalchemy import BigInteger, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AppUser, Entity, EntityAssociationHistory, EntityIdentifier, EntityIndicator, FraudSubtype, FraudType, HistoricalIndicator, Incident, IncidentEntity
from app.schemas.intelligence import EntityAssociationHistoryItem, EntityAssociationItem, EntityCreate, EntityDetail, EntityIndicatorAssociation, EntityListItem, EntityPage, EntityUpdate
from app.services.audit import record_audit
from app.services.field_crypto import decrypt_field, encrypt_field, lookup_hmac

_PROFILE_FIELDS = {
    "full_name": ("Full Name", 255), "alias": ("Alias", 255),
    "identification_reference": ("Identification Reference", 255),
    "telephone_number": ("Telephone Number", 100), "email": ("Email Address", 254),
    "address": ("Address", 500), "country_region": ("Country/Region", 100), "notes": ("Notes", 10000),
}


def _clean(value: str | None) -> str | None:
    return " ".join(value.split()) if value and value.strip() else None


def _identifier_values(data: dict) -> dict[str, list[str]]:
    values = {}
    for field, (kind, _) in _PROFILE_FIELDS.items():
        value = _clean(data.get(field))
        if value:
            values[kind] = [value]
    if "bank_account_references" in data:
        refs = [_clean(v) for v in data.get("bank_account_references") or []]
        values["Bank Account"] = list(dict.fromkeys(v for v in refs if v))
    return values


def _save_identifiers(db: Session, entity_id: uuid.UUID, values: dict[str, list[str]]) -> None:
    for kind, items in values.items():
        if len(kind) > 30:
            raise HTTPException(422, "Identifier type is invalid")
        for value in items:
            digest = lookup_hmac(kind, value)
            if kind not in {"Full Name", "Alias"}:
                db.execute(select(func.pg_advisory_xact_lock(cast(func.hashtext(digest), BigInteger))))
                duplicate = db.scalar(select(EntityIdentifier.entity_id).where(
                    EntityIdentifier.identifier_type == kind, EntityIdentifier.lookup_hmac == digest,
                    EntityIdentifier.entity_id != entity_id,
                ).limit(1))
                if duplicate:
                    raise HTTPException(409, "A profile with this protected identifier already exists. Search People & Organizations and link the existing profile instead of creating a duplicate.")
            exists = db.scalar(select(EntityIdentifier).where(EntityIdentifier.entity_id == entity_id,
                EntityIdentifier.identifier_type == kind, EntityIdentifier.lookup_hmac == digest))
            if exists:
                exists.is_current = True
                continue
            db.add(EntityIdentifier(entity_id=entity_id, identifier_type=kind,
                                    value_encrypted=encrypt_field(value), lookup_hmac=digest))


def _read_identifiers(db: Session, entity_id: uuid.UUID, sensitive: bool) -> dict[str, list[str]]:
    rows = db.scalars(select(EntityIdentifier).where(EntityIdentifier.entity_id == entity_id,
        EntityIdentifier.is_current.is_(True)).order_by(EntityIdentifier.created_at))
    values: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        value = decrypt_field(row.value_encrypted) if sensitive else None
        if value is not None:
            values[row.identifier_type].append(value)
    return dict(values)


def _history(db: Session, incident_id: uuid.UUID, entity_id: uuid.UUID):
    rows = db.execute(select(EntityAssociationHistory, AppUser.full_name)
        .join(AppUser, AppUser.id == EntityAssociationHistory.changed_by_id)
        .where(EntityAssociationHistory.incident_id == incident_id, EntityAssociationHistory.entity_id == entity_id)
        .order_by(EntityAssociationHistory.changed_at))
    return [EntityAssociationHistoryItem(previous_status=h.previous_status, new_status=h.new_status, reason=h.reason,
        evidence_reference=h.evidence_reference, changed_by=name, changed_at=h.changed_at) for h, name in rows]


def _associations(db: Session, entity_id: uuid.UUID):
    rows = db.execute(select(IncidentEntity, Incident.incident_ref, func.coalesce(Incident.date_detected, Incident.incident_date))
        .join(Incident, Incident.id == IncidentEntity.incident_id).where(IncidentEntity.entity_id == entity_id)
        .order_by(func.coalesce(Incident.date_detected, Incident.incident_date).desc(), Incident.incident_ref))
    return [EntityAssociationItem(incident_id=link.incident_id, incident_ref=ref, detection_date=detected,
        role=link.role, association_status=link.association_status, source=link.source,
        evidence_reference=link.evidence_reference,
        confidence=format(link.confidence, ".2f") if link.confidence is not None else None,
        history=_history(db, link.incident_id, entity_id)) for link, ref, detected in rows]


def _status_map(db: Session, entity_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    grouped: dict[uuid.UUID, set[str]] = defaultdict(set)
    for entity_id, value in db.execute(select(IncidentEntity.entity_id, IncidentEntity.association_status)
            .where(IncidentEntity.entity_id.in_(entity_ids))):
        grouped[entity_id].add(value)
    return {key: (next(iter(values)) if len(values) == 1 else "Multiple") for key, values in grouped.items()}


def list_entities(db: Session, *, search: str | None, entity_type: str | None, association_status: str | None,
                  page: int, page_size: int, sensitive: bool, entity_ids: list[uuid.UUID] | None = None,
                  actor_id: uuid.UUID | None = None) -> EntityPage:
    stmt = select(Entity, func.count(IncidentEntity.incident_id)).outerjoin(IncidentEntity, IncidentEntity.entity_id == Entity.id).group_by(Entity.id)
    if entity_type:
        stmt = stmt.where(Entity.entity_type == entity_type)
    if association_status:
        stmt = stmt.where(Entity.id.in_(select(IncidentEntity.entity_id).where(IncidentEntity.association_status == association_status)))
    if entity_ids is not None:
        stmt = stmt.where(Entity.id.in_(entity_ids))
    if search:
        stmt = stmt.where(Entity.entity_ref.ilike(f"%{search.strip()}%"))
    count = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(Entity.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    statuses = _status_map(db, [entity.id for entity, _ in rows])
    items = []
    for entity, n in rows:
        ident = _read_identifiers(db, entity.id, sensitive)
        items.append(EntityListItem(id=entity.id, entity_ref=entity.entity_ref, entity_type=entity.entity_type,
            full_name=(ident.get("Full Name") or [None])[0], alias=(ident.get("Alias") or [None])[0],
            association_status=statuses.get(entity.id, "Unknown"), first_observed_date=entity.first_observed_date,
            last_observed_date=entity.last_observed_date, incident_count=n))
    result = EntityPage(items=items, total=count, page=page, page_size=page_size)
    if sensitive and actor_id:
        record_audit(db, user_id=actor_id, action="ENTITY_SENSITIVE_LISTED", record_type="entity_list",
                     details=f"page={page}; page_size={page_size}; returned={len(items)}")
        db.commit()
    return result


def search_entities(db: Session, value: str, *, sensitive: bool, actor_id: uuid.UUID, page: int, page_size: int) -> EntityPage:
    if not sensitive:
        raise HTTPException(403, "Sensitive entity search is not permitted")
    kinds = ["Full Name", "Alias", "Identification Reference", "Telephone Number", "Email Address", "Bank Account"]
    digests = [lookup_hmac(kind, value) for kind in kinds]
    ids = set(db.scalars(select(EntityIdentifier.entity_id).where(EntityIdentifier.lookup_hmac.in_(digests)).distinct()))
    ids.update(db.scalars(select(EntityIndicator.entity_id).join(HistoricalIndicator, HistoricalIndicator.id == EntityIndicator.indicator_id)
        .where(HistoricalIndicator.lookup_hmac.in_(digests)).distinct()))
    result = list_entities(db, search=None, entity_type=None, association_status=None, page=page,
                           page_size=page_size, sensitive=True, entity_ids=list(ids))
    record_audit(db, user_id=actor_id, action="ENTITY_SENSITIVE_SEARCHED", record_type="entity_search",
                 details="Protected exact-match search")
    db.commit()
    return result


def get_entity(db: Session, entity_id: uuid.UUID, *, sensitive: bool, include_indicators: bool = False,
               reveal_indicators: bool = False) -> EntityDetail:
    entity = db.get(Entity, entity_id)
    if entity is None:
        raise HTTPException(404, "Entity not found")
    associations = _associations(db, entity_id)
    identifiers = _read_identifiers(db, entity_id, sensitive)
    associated_indicators = []
    if include_indicators:
        rows = db.execute(select(HistoricalIndicator.id, HistoricalIndicator.indicator_type, HistoricalIndicator.value_encrypted)
            .join(EntityIndicator, EntityIndicator.indicator_id == HistoricalIndicator.id)
            .where(EntityIndicator.entity_id == entity_id)
            .order_by(HistoricalIndicator.indicator_type, HistoricalIndicator.id))
        associated_indicators = [EntityIndicatorAssociation(
            indicator_id=indicator_id, indicator_type=kind,
            value=decrypt_field(encrypted) if reveal_indicators else "[restricted]")
            for indicator_id, kind, encrypted in rows]
    statuses = {item.association_status for item in associations}
    status = (next(iter(statuses)) if len(statuses) == 1 else "Multiple") if statuses else "Unknown"
    return EntityDetail(id=entity.id, entity_ref=entity.entity_ref, entity_type=entity.entity_type,
        full_name=(identifiers.get("Full Name") or [None])[0], alias=(identifiers.get("Alias") or [None])[0],
        association_status=status, first_observed_date=entity.first_observed_date, last_observed_date=entity.last_observed_date,
        incident_count=len(associations), identifiers=identifiers, associated_indicators=associated_indicators,
        associations=associations,
        notes=(identifiers.get("Notes") or [None])[0])


def create_entity(db: Session, data: EntityCreate, actor_id: uuid.UUID, *, sensitive: bool,
                  include_indicators: bool = False, reveal_indicators: bool = False) -> EntityDetail:
    entity = Entity(entity_ref=f"EFM-ENT-{uuid.uuid4().hex[:12].upper()}", entity_type=data.entity_type,
                    association_status="Reported", created_by_id=actor_id)
    db.add(entity)
    db.flush()
    _save_identifiers(db, entity.id, _identifier_values(data.model_dump(exclude_unset=True)))
    if data.incident_id:
        link_entity(db, entity.id, data.incident_id, data.model_dump(), actor_id)
    record_audit(db, user_id=actor_id, action="ENTITY_CREATED", record_type="entity", record_ref=entity.entity_ref,
                 new_value={"entity_type": entity.entity_type, "identified_fields": sorted(_identifier_values(data.model_dump(exclude_unset=True)))})
    db.commit()
    return get_entity(db, entity.id, sensitive=sensitive, include_indicators=include_indicators,
                      reveal_indicators=reveal_indicators)


def update_entity(db: Session, entity_id: uuid.UUID, data: EntityUpdate, actor_id: uuid.UUID, *, sensitive: bool,
                  include_indicators: bool = False, reveal_indicators: bool = False) -> EntityDetail:
    entity = db.get(Entity, entity_id)
    if entity is None:
        raise HTTPException(404, "Entity not found")
    provided = data.model_dump(exclude_unset=True)
    reason = provided.pop("reason")
    if "entity_type" in provided:
        entity.entity_type = provided.pop("entity_type")
    values = _identifier_values(provided)
    changed_kinds = []
    for field, (identifier_type, _) in _PROFILE_FIELDS.items():
        if field not in provided:
            continue
        target = values.get(identifier_type, [])
        rows = list(db.scalars(select(EntityIdentifier).where(EntityIdentifier.entity_id == entity.id,
            EntityIdentifier.identifier_type == identifier_type, EntityIdentifier.is_current.is_(True))))
        for row in rows:
            row.is_current = False
        if target:
            _save_identifiers(db, entity.id, {identifier_type: target})
        changed_kinds.append(field)
    if "bank_account_references" in provided:
        old = list(db.scalars(select(EntityIdentifier).where(EntityIdentifier.entity_id == entity.id,
            EntityIdentifier.identifier_type == "Bank Account", EntityIdentifier.is_current.is_(True))))
        for row in old:
            row.is_current = False
        if values.get("Bank Account"):
            _save_identifiers(db, entity.id, {"Bank Account": values["Bank Account"]})
        changed_kinds.append("Bank Account")
    if "entity_type" in data.model_fields_set:
        changed_kinds.append("entity_type")
    record_audit(db, user_id=actor_id, action="ENTITY_UPDATED", record_type="entity", record_ref=entity.entity_ref,
        previous_value={"changed_fields": changed_kinds}, new_value={"changed_fields": changed_kinds}, details=reason)
    db.commit()
    return get_entity(db, entity.id, sensitive=sensitive, include_indicators=include_indicators,
                      reveal_indicators=reveal_indicators)


def link_entity(db: Session, entity_id: uuid.UUID, incident_id: uuid.UUID, data: dict, actor_id: uuid.UUID) -> None:
    entity = db.get(Entity, entity_id)
    incident = db.get(Incident, incident_id)
    if entity is None or incident is None:
        raise HTTPException(404, "Entity or incident not found")
    if db.get(IncidentEntity, (incident_id, entity_id)):
        raise HTTPException(409, "Entity is already associated with this incident")
    source = _clean(data.get("source"))
    if not source:
        raise HTTPException(422, "Association source is required")
    link = IncidentEntity(incident_id=incident_id, entity_id=entity_id, role=_clean(data.get("association_role") or data.get("role")),
        association_status="Reported", source=source, evidence_reference=_clean(data.get("evidence_reference")),
        confidence=data.get("confidence"))
    db.add(link)
    db.flush()
    db.add(EntityAssociationHistory(incident_id=incident_id, entity_id=entity_id, previous_status=None,
        new_status="Reported", reason="Initial reported association", evidence_reference=link.evidence_reference,
        changed_by_id=actor_id))
    observed = incident.date_detected or incident.incident_date
    entity.first_observed_date = min(entity.first_observed_date, observed) if entity.first_observed_date else observed
    entity.last_observed_date = max(entity.last_observed_date, observed) if entity.last_observed_date else observed
    record_audit(db, user_id=actor_id, action="ENTITY_INCIDENT_ASSOCIATED", record_type="entity",
        record_ref=entity.entity_ref, new_value={"incident_ref": incident.incident_ref, "association_status": "Reported", "role": link.role})


def add_incident_association(db: Session, entity_id: uuid.UUID, incident_id: uuid.UUID, data, actor_id: uuid.UUID, *, sensitive: bool,
                              include_indicators: bool = False, reveal_indicators: bool = False) -> EntityDetail:
    link_entity(db, entity_id, incident_id, data.model_dump(), actor_id)
    db.commit()
    return get_entity(db, entity_id, sensitive=sensitive, include_indicators=include_indicators,
                      reveal_indicators=reveal_indicators)


def update_incident_role(db: Session, entity_id: uuid.UUID, incident_id: uuid.UUID, data, actor_id: uuid.UUID, *, sensitive: bool,
                         include_indicators: bool = False, reveal_indicators: bool = False) -> EntityDetail:
    link = db.get(IncidentEntity, (incident_id, entity_id))
    if link is None:
        raise HTTPException(404, "Entity association not found")
    entity = db.get(Entity, entity_id)
    incident = db.get(Incident, incident_id)
    next_role = _clean(data.role)
    if link.role == next_role:
        raise HTTPException(422, "The incident relationship role has not changed")
    previous_role = link.role
    link.role = next_role
    record_audit(db, user_id=actor_id, action="ENTITY_INCIDENT_ROLE_UPDATED", record_type="entity",
        record_ref=entity.entity_ref,
        previous_value={"incident_ref": incident.incident_ref, "role": previous_role},
        new_value={"incident_ref": incident.incident_ref, "role": next_role}, details=data.reason.strip())
    db.commit()
    return get_entity(db, entity_id, sensitive=sensitive, include_indicators=include_indicators,
                      reveal_indicators=reveal_indicators)


def review_association(db: Session, entity_id: uuid.UUID, incident_id: uuid.UUID, data, actor_id: uuid.UUID, *, sensitive: bool,
                       include_indicators: bool = False, reveal_indicators: bool = False) -> EntityDetail:
    link = db.get(IncidentEntity, (incident_id, entity_id))
    if link is None:
        raise HTTPException(404, "Entity association not found")
    if link.association_status == data.association_status:
        raise HTTPException(422, "Entity association already has this status")
    previous = link.association_status
    link.association_status = data.association_status
    link.source = _clean(data.source) or link.source
    link.evidence_reference = _clean(data.evidence_reference) or link.evidence_reference
    if data.confidence is not None:
        link.confidence = data.confidence
    from datetime import UTC, datetime
    link.reviewed_by_id = actor_id
    link.reviewed_at = datetime.now(UTC)
    link.review_reason = data.reason.strip()
    db.add(EntityAssociationHistory(incident_id=incident_id, entity_id=entity_id, previous_status=previous,
        new_status=data.association_status, reason=data.reason.strip(), evidence_reference=link.evidence_reference,
        changed_by_id=actor_id))
    entity = db.get(Entity, entity_id)
    incident = db.get(Incident, incident_id)
    record_audit(db, user_id=actor_id, action="ENTITY_ASSOCIATION_REVIEWED", record_type="entity",
        record_ref=entity.entity_ref, previous_value={"association_status": previous},
        new_value={"association_status": data.association_status, "incident_ref": incident.incident_ref}, details=data.reason.strip())
    db.commit()
    return get_entity(db, entity_id, sensitive=sensitive, include_indicators=include_indicators,
                      reveal_indicators=reveal_indicators)
