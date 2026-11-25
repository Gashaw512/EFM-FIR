"""Victim profiles with encrypted personal fields and currency-safe incident links."""
import uuid

from fastapi import HTTPException
from sqlalchemy import BigInteger, cast, func, or_, select
from sqlalchemy.orm import Session

from app.models import AppUser, Branch, FinancialImpact, HistoricalIndicator, Incident, IncidentVictim, Victim, VictimIndicator
from app.schemas.intelligence import VictimCreate, VictimIndicatorAssociation, VictimLinkItem, VictimListItem, VictimPage, VictimReview, VictimUpdate
from app.services.audit import record_audit
from app.services.field_crypto import decrypt_field, encrypt_field, lookup_hmac


def _link_items(db: Session, victim_id: uuid.UUID) -> list[VictimLinkItem]:
    rows = db.execute(select(IncidentVictim, Incident, FinancialImpact)
        .join(Incident, Incident.id == IncidentVictim.incident_id)
        .outerjoin(FinancialImpact, FinancialImpact.incident_id == Incident.id)
        .where(IncidentVictim.victim_id == victim_id).order_by(Incident.incident_ref))
    result = []
    for _link, incident, fin in rows:
        exposure = fin.total_exposure if fin else None
        loss = fin.actual_loss if fin else None
        recovered = fin.recovered_amount if fin else None
        net_loss = loss - recovered if loss is not None and recovered is not None else None
        result.append(VictimLinkItem(incident_id=incident.id, incident_ref=incident.incident_ref,
            currency=fin.currency if fin else _link.currency,
            reported_exposure=format(exposure, ".2f") if exposure is not None else None,
            actual_loss=format(loss, ".2f") if loss is not None else None,
            recovered_amount=format(recovered, ".2f") if recovered is not None else None,
            net_loss=format(net_loss, ".2f") if net_loss is not None else None))
    return result


def _item(db: Session, victim: Victim, *, sensitive: bool, include_indicators: bool = False,
          reveal_indicators: bool = False) -> VictimListItem:
    if sensitive:
        name = decrypt_field(victim.full_name_encrypted)
        customer_ref = decrypt_field(victim.customer_reference_encrypted) or victim.customer_reference
        account = decrypt_field(victim.account_reference_encrypted)
        phone = decrypt_field(victim.phone_encrypted)
        email = decrypt_field(victim.email_encrypted)
        address = decrypt_field(victim.address_encrypted)
        contact = decrypt_field(victim.contact_reference_encrypted)
        notes = decrypt_field(victim.internal_notes_encrypted)
    else:
        name = "[restricted]" if victim.full_name_encrypted else None
        customer_ref = "[restricted]" if victim.customer_reference_hmac or victim.customer_reference else None
        account = "[restricted]" if victim.account_reference_hmac else None
        phone = "[restricted]" if victim.phone_hmac else None
        email = "[restricted]" if victim.email_hmac else None
        address = "[restricted]" if victim.address_encrypted else None
        contact = "[restricted]" if victim.contact_reference_encrypted else None
        notes = None
    branch = db.get(Branch, victim.branch_id).name if victim.branch_id and db.get(Branch, victim.branch_id) else None
    associated_indicators = []
    if include_indicators:
        rows = db.execute(
            select(HistoricalIndicator)
            .join(VictimIndicator, VictimIndicator.indicator_id == HistoricalIndicator.id)
            .where(VictimIndicator.victim_id == victim.id)
            .order_by(HistoricalIndicator.indicator_type, HistoricalIndicator.id)
        ).scalars()
        associated_indicators = [VictimIndicatorAssociation(
            indicator_id=item.id,
            indicator_type=item.indicator_type,
            value=decrypt_field(item.value_encrypted) if reveal_indicators else "[restricted]",
        ) for item in rows]
    return VictimListItem(id=victim.id, victim_ref=victim.victim_ref, full_name=name,
        customer_reference=customer_ref, account_reference=account, telephone_number=phone,
        email=email, address=address, contact_reference=contact, notes=notes, branch=branch,
        branch_id=victim.branch_id,
        customer_segment=victim.customer_segment, claim_status=victim.claim_status,
        notification_status=victim.notification_status, links=_link_items(db, victim.id),
        associated_indicators=associated_indicators)


def _hashes(data: dict) -> dict[str, str | None]:
    values = {
        "customer_reference": ("Customer Reference", data.get("customer_reference")),
        "account_reference": ("Bank Account", data.get("account_reference")),
        "phone": ("Telephone Number", data.get("telephone_number")),
        "email": ("Email Address", data.get("email")),
    }
    return {field: lookup_hmac(kind, value) if value and value.strip() else None for field, (kind, value) in values.items()}


def _check_duplicate(db: Session, hashes: dict[str, str | None], excluding: uuid.UUID | None = None) -> None:
    for digest in sorted({value for value in hashes.values() if value}):
        db.execute(select(func.pg_advisory_xact_lock(cast(func.hashtext(digest), BigInteger))))
    clauses = []
    for field, digest in hashes.items():
        if digest:
            clauses.append(getattr(Victim, f"{field}_hmac") == digest)
    if not clauses:
        raise HTTPException(422, "At least one exact-match identifier is required")
    stmt = select(Victim.id).where(or_(*clauses))
    if excluding:
        stmt = stmt.where(Victim.id != excluding)
    if db.scalar(stmt.limit(1)):
        raise HTTPException(409, "A victim with the same protected identifier already exists")


def _sensitive_fields(db: Session, victim: Victim, values: dict) -> list[str]:
    field_map = {
        "full_name": "full_name_encrypted", "customer_reference": "customer_reference_encrypted",
        "account_reference": "account_reference_encrypted", "telephone_number": "phone_encrypted",
        "email": "email_encrypted", "address": "address_encrypted",
        "contact_reference": "contact_reference_encrypted", "notes": "internal_notes_encrypted",
    }
    hashes = _hashes(values)
    changed = []
    for field, column in field_map.items():
        if field not in values:
            continue
        value = values[field]
        value = " ".join(value.split()) if isinstance(value, str) and value.strip() else None
        setattr(victim, column, encrypt_field(value))
        changed.append(field)
    input_fields = {"customer_reference": "customer_reference", "account_reference": "account_reference",
                    "phone": "telephone_number", "email": "email"}
    for field, digest in hashes.items():
        if input_fields[field] in values:
            setattr(victim, f"{field}_hmac", digest)
    return changed


def create_victim(db: Session, data: VictimCreate, actor_id: uuid.UUID, *, sensitive: bool) -> VictimListItem:
    values = data.model_dump(exclude_unset=True)
    hashes = _hashes(values)
    _check_duplicate(db, hashes)
    incident = db.get(Incident, data.incident_id) if data.incident_id else None
    if data.incident_id and incident is None:
        raise HTTPException(404, "Incident not found")
    if data.branch_id and db.get(Branch, data.branch_id) is None:
        raise HTTPException(422, "Branch does not exist")
    victim = Victim(victim_ref=f"EFM-VIC-{uuid.uuid4().hex[:12].upper()}",
        branch_id=data.branch_id, customer_segment=data.customer_segment,
        created_by_id=actor_id, customer_reference=None)
    db.add(victim)
    db.flush()
    changed = _sensitive_fields(db, victim, values)
    if incident is not None:
        _add_incident_link(db, victim, incident, actor_id)
    record_audit(db, user_id=actor_id, action="VICTIM_CREATED", record_type="victim",
        record_ref=victim.victim_ref, new_value={"protected_fields": changed})
    db.commit()
    return _item(db, victim, sensitive=sensitive)


def list_victims(db: Session, *, search: str | None, page: int, page_size: int, sensitive: bool, actor_id: uuid.UUID | None = None) -> VictimPage:
    stmt = select(Victim)
    if search:
        stmt = stmt.where(Victim.victim_ref.ilike(f"%{search.strip()}%"))
    count = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Victim.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    if sensitive and actor_id:
        record_audit(db, user_id=actor_id, action="VICTIM_SENSITIVE_LISTED", record_type="victim_list",
                     details=f"page={page}; page_size={page_size}; returned={len(rows)}")
        for victim in rows:
            record_audit(
                db, user_id=actor_id, action="VICTIM_SENSITIVE_VIEWED",
                record_type="victim", record_ref=victim.victim_ref,
                details="Sensitive victim fields returned in directory listing",
            )
        db.commit()
    return VictimPage(items=[_item(db, row, sensitive=sensitive) for row in rows], total=count, page=page, page_size=page_size)


def search_victims(db: Session, value: str, *, sensitive: bool, actor_id: uuid.UUID, page: int, page_size: int) -> VictimPage:
    hashes = [lookup_hmac(kind, value) for kind in ("Customer Reference", "Bank Account", "Telephone Number", "Email Address")]
    stmt = select(Victim).where(or_(Victim.customer_reference_hmac == hashes[0], Victim.account_reference_hmac == hashes[1],
                                   Victim.phone_hmac == hashes[2], Victim.email_hmac == hashes[3]))
    count = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Victim.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    record_audit(db, user_id=actor_id, action="VICTIM_SEARCHED", record_type="victim_search", details="Protected exact-match search")
    if sensitive:
        for victim in rows:
            record_audit(
                db, user_id=actor_id, action="VICTIM_SENSITIVE_SEARCH_RESULT_VIEWED",
                record_type="victim", record_ref=victim.victim_ref,
                details=f"Protected exact-match search result; page={page}",
            )
    db.commit()
    return VictimPage(items=[_item(db, row, sensitive=sensitive) for row in rows], total=count, page=page, page_size=page_size)


def get_victim(db: Session, victim_id: uuid.UUID, *, sensitive: bool, actor_id: uuid.UUID | None = None,
               include_indicators: bool = False, reveal_indicators: bool = False) -> VictimListItem:
    victim = db.get(Victim, victim_id)
    if victim is None:
        raise HTTPException(404, "Victim not found")
    if sensitive and actor_id:
        record_audit(db, user_id=actor_id, action="VICTIM_SENSITIVE_VIEWED", record_type="victim", record_ref=victim.victim_ref)
        db.commit()
    result = _item(db, victim, sensitive=sensitive, include_indicators=include_indicators,
                   reveal_indicators=reveal_indicators)
    if include_indicators and result.associated_indicators and actor_id:
        record_audit(db, user_id=actor_id, action="VICTIM_INDICATORS_VIEWED", record_type="victim",
                     record_ref=victim.victim_ref,
                     details=f"Viewed {len(result.associated_indicators)} linked indicator association(s); values_revealed={reveal_indicators}")
        db.commit()
    return result


def update_victim(db: Session, victim_id: uuid.UUID, data: VictimUpdate, actor_id: uuid.UUID, *, sensitive: bool) -> VictimListItem:
    victim = db.get(Victim, victim_id)
    if victim is None:
        raise HTTPException(404, "Victim not found")
    values = data.model_dump(exclude_unset=True)
    reason = values.pop("reason")
    hashes = _hashes(values)
    projected = {
        "customer_reference": hashes["customer_reference"] if "customer_reference" in values else victim.customer_reference_hmac,
        "account_reference": hashes["account_reference"] if "account_reference" in values else victim.account_reference_hmac,
        "phone": hashes["phone"] if "telephone_number" in values else victim.phone_hmac,
        "email": hashes["email"] if "email" in values else victim.email_hmac,
    }
    _check_duplicate(db, projected, excluding=victim_id)
    if "branch_id" in values:
        if values["branch_id"] and db.get(Branch, values["branch_id"]) is None:
            raise HTTPException(422, "Branch does not exist")
        victim.branch_id = values["branch_id"]
    if "customer_segment" in values:
        victim.customer_segment = values["customer_segment"]
    changed = _sensitive_fields(db, victim, values)
    record_audit(db, user_id=actor_id, action="VICTIM_UPDATED", record_type="victim", record_ref=victim.victim_ref,
        previous_value={"changed_fields": changed}, new_value={"changed_fields": changed}, details=reason)
    db.commit()
    return _item(db, victim, sensitive=sensitive)


def review_victim(db: Session, victim_id: uuid.UUID, data: VictimReview, actor_id: uuid.UUID, *, sensitive: bool) -> VictimListItem:
    victim = db.get(Victim, victim_id)
    if victim is None:
        raise HTTPException(404, "Victim not found")
    old = {"claim_status": victim.claim_status, "notification_status": victim.notification_status}
    if "claim_status" in data.model_fields_set:
        victim.claim_status = data.claim_status
    if "notification_status" in data.model_fields_set:
        victim.notification_status = data.notification_status
    record_audit(db, user_id=actor_id, action="VICTIM_STATUS_REVIEWED", record_type="victim",
        record_ref=victim.victim_ref, previous_value=old,
        new_value={"claim_status": victim.claim_status, "notification_status": victim.notification_status}, details=data.reason)
    db.commit()
    return _item(db, victim, sensitive=sensitive)


def _add_incident_link(db: Session, victim: Victim, incident: Incident, actor_id: uuid.UUID) -> None:
    if db.get(IncidentVictim, (incident.id, victim.id)):
        raise HTTPException(409, "Victim is already linked to this incident")
    financial = db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == incident.id))
    db.add(IncidentVictim(incident_id=incident.id, victim_id=victim.id, currency=financial.currency if financial else None))
    record_audit(db, user_id=actor_id, action="VICTIM_INCIDENT_ASSOCIATED", record_type="victim",
        record_ref=victim.victim_ref, new_value={"incident_ref": incident.incident_ref})


def link_victim(db: Session, victim_id: uuid.UUID, incident_id: uuid.UUID, actor_id: uuid.UUID, *, sensitive: bool) -> VictimListItem:
    victim = db.get(Victim, victim_id)
    incident = db.get(Incident, incident_id)
    if victim is None or incident is None:
        raise HTTPException(404, "Victim or incident not found")
    _add_incident_link(db, victim, incident, actor_id)
    db.commit()
    return _item(db, victim, sensitive=sensitive)


def unlink_victim(db: Session, victim_id: uuid.UUID, incident_id: uuid.UUID, actor_id: uuid.UUID) -> None:
    victim = db.get(Victim, victim_id)
    incident = db.get(Incident, incident_id)
    if victim is None or incident is None:
        raise HTTPException(404, "Victim or incident not found")
    association = db.get(IncidentVictim, (incident_id, victim_id))
    if association is None:
        raise HTTPException(404, "Victim is not linked to this incident")
    db.delete(association)
    record_audit(db, user_id=actor_id, action="VICTIM_INCIDENT_UNLINKED", record_type="victim",
        record_ref=victim.victim_ref, previous_value={"incident_ref": incident.incident_ref})
    db.commit()
