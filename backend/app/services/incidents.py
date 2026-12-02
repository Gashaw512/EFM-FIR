"""Incident registry operations using existing incident, financial, history and audit models."""
import hashlib
import json
import uuid
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import Select, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.models import (
    AppUser,
    AuditLog,
    Branch,
    Entity,
    FinancialImpact,
    FraudSubtype,
    FraudType,
    Incident,
    IncidentEntity,
    EntityIdentifier,
    IncidentIndicator,
    IncidentSource,
    IncidentStatus,
    IncidentStatusHistory,
    IncidentVictim,
    HistoricalIndicator,
    RelatedIncident,
    SystemSetting,
    Victim,
)
from app.schemas.incident import (
    IncidentConfirmationChange,
    IncidentCreate,
    IncidentDetail,
    IncidentEntityAssociation,
    IncidentIndicatorAssociation,
    IncidentListItem,
    IncidentPage,
    IncidentStatusChange,
    IncidentVictimAssociation,
    IncidentVictimAssociationHistoryItem,
    RelatedHistoricalIncident,
    IncidentUpdate,
    StatusHistoryItem,
)
from app.services.audit import record_audit
from app.services.field_crypto import decrypt_field


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Incident not found")


def _bundle_query():
    assigned_user = aliased(AppUser)
    return (
        select(
            Incident,
            FraudType.name,
            FraudSubtype.name,
            IncidentStatus.name,
            AppUser.full_name,
            FinancialImpact,
            assigned_user.full_name,
            Branch.name,
        )
        .outerjoin(FraudType, FraudType.id == Incident.fraud_type_id)
        .outerjoin(FraudSubtype, FraudSubtype.id == Incident.fraud_subtype_id)
        .outerjoin(IncidentStatus, IncidentStatus.id == Incident.status_id)
        .join(AppUser, AppUser.id == Incident.registered_by_id)
        .outerjoin(FinancialImpact, FinancialImpact.incident_id == Incident.id)
        .outerjoin(assigned_user, assigned_user.id == Incident.assigned_officer_id)
        .outerjoin(Branch, Branch.id == Incident.branch_id)
    )


def _amount(value: Decimal | None) -> str | None:
    return format(value, ".2f") if value is not None else None


def _import_incomplete_now(incident: Incident, financial: FinancialImpact | None) -> bool:
    return any((
        incident.date_detected is None,
        incident.fraud_type_id is None,
        incident.fraud_subtype_id is None,
        incident.status_id is None,
        incident.branch_id is None,
        incident.severity is None,
        incident.control_gap_identified is None or not incident.control_gap_identified.strip(),
        not incident.brief_description or not incident.brief_description.strip(),
        financial is None or financial.currency is None,
        financial is None or financial.actual_loss is None,
        financial is None or financial.recovered_amount is None,
    ))


def _item(row, import_data: dict | None = None) -> IncidentListItem:
    incident, category, fraud_type, incident_status, registered_by, financial, _assigned, responsible_branch = row
    loss = financial.actual_loss if financial else None
    recovered = financial.recovered_amount if financial else None
    return IncidentListItem(
        id=incident.id,
        incident_ref=incident.incident_ref,
        registered_by_user_id=incident.registered_by_id,
        date_detected=incident.date_detected,
        channel=incident.fraud_channel,
        fraud_category=category,
        fraud_type=fraud_type,
        severity=incident.severity,
        brief_description=incident.brief_description,
        financial_loss=_amount(loss),
        amount_recovered=_amount(recovered),
        net_loss=_amount(loss - recovered) if loss is not None and recovered is not None else None,
        currency=financial.currency if financial else None,
        status=incident_status,
        registered_by=registered_by,
        responsible_branch=responsible_branch,
        imported_from_excel=bool(import_data),
        import_batch_id=import_data.get("batch_id") if import_data else None,
        import_source_row=import_data.get("source_row") if import_data else None,
        import_missing_fields=import_data.get("missing_fields", []) if import_data else [],
        import_outcome=("incomplete" if _import_incomplete_now(incident, financial) else "complete") if import_data else None,
        imported_source_status=import_data.get("source_status") if import_data else None,
    )


def _detail(
    db: Session,
    incident_id: uuid.UUID,
    *,
    oversight: bool = False,
    include_entities: bool = False,
    reveal_entities: bool = False,
    include_indicators: bool = False,
    reveal_indicators: bool = False,
    include_victims: bool = False,
    reveal_victims: bool = False,
) -> IncidentDetail:
    row = db.execute(_bundle_query().where(Incident.id == incident_id)).one_or_none()
    if row is None:
        raise _not_found()
    incident, _category, _fraud_type, _incident_status, _registered, financial, assigned, responsible_branch = row
    if oversight:
        item_fields = _item(row).model_dump()
        # Keep this projection authoritative so both detail scopes preserve the
        # nullable branch name returned by the joined incident query.
        item_fields["responsible_branch"] = responsible_branch
        from app.services.organization import fraud_type_ownership, scenario_for_incident
        legacy_scenario_fields = scenario_for_incident(db, incident.fraud_scenario_id, incident.incident_date)
        legacy_scenario_fields = {key: value for key, value in legacy_scenario_fields.items() if key.startswith("fraud_scenario_")}
        type_ownership = fraud_type_ownership(db, incident.fraud_type_id, when=incident.incident_date) if incident.fraud_type_id else None
        return IncidentDetail(
            **item_fields,
            view_scope="oversight",
            historical_excel_registrar=None,
            fraud_category_id=incident.fraud_type_id,
            fraud_type_id=incident.fraud_subtype_id,
            **legacy_scenario_fields,
            primary_department_id=type_ownership["primary_department_id"] if type_ownership else None,
            supporting_department_ids=[item["id"] for item in type_ownership["supporting_departments"]] if type_ownership else [],
            primary_department_name=type_ownership["primary_department_name"] if type_ownership else None,
            supporting_department_names=[item["name"] for item in type_ownership["supporting_departments"]] if type_ownership else [],
            ownership_needs_review=type_ownership["needs_review"] if type_ownership else False,
            branch_id=incident.branch_id,
            incident_date=incident.incident_date,
            date_reported=incident.date_reported,
            detailed_description=None,
            control_gap_identified=None,
            amount_involved=_amount(financial.total_exposure if financial else None),
            detection_method=None,
            incident_location=None,
            external_reference=None,
            transaction_reference=None,
            investigation_status=None,
            is_confirmed_fraud=incident.is_confirmed_fraud,
            assigned_officer=None,
            created_at=incident.created_at,
            updated_at=incident.updated_at,
            status_history=[],
        )

    from_status = aliased(IncidentStatus)
    to_status = aliased(IncidentStatus)
    status_history_rows = db.execute(
        select(
            from_status.name,
            to_status.name,
            AppUser.full_name,
            IncidentStatusHistory.changed_at,
            IncidentStatusHistory.reason,
        )
        .select_from(IncidentStatusHistory)
        .outerjoin(from_status, from_status.id == IncidentStatusHistory.from_status_id)
        .join(to_status, to_status.id == IncidentStatusHistory.to_status_id)
        .join(AppUser, AppUser.id == IncidentStatusHistory.changed_by_id)
        .where(IncidentStatusHistory.incident_id == incident_id)
        .order_by(IncidentStatusHistory.changed_at, IncidentStatusHistory.id)
    ).all()
    associated_entities = []
    if include_entities:
        rows = db.execute(
            select(IncidentEntity.entity_id, Entity.entity_ref, Entity.entity_type, IncidentEntity.role,
                   IncidentEntity.association_status, IncidentEntity.confidence)
            .join(Entity, Entity.id == IncidentEntity.entity_id)
            .where(IncidentEntity.incident_id == incident_id)
            .order_by(Entity.entity_ref)
        ).all()
        encrypted_names = dict(db.execute(
            select(EntityIdentifier.entity_id, EntityIdentifier.value_encrypted)
            .where(
                EntityIdentifier.entity_id.in_([item[0] for item in rows]),
                EntityIdentifier.identifier_type == "Full Name",
                EntityIdentifier.is_current.is_(True),
            )
        ).all()) if rows else {}
        associated_entities = [IncidentEntityAssociation(
            entity_id=entity_id,
            entity_ref=entity_ref,
            entity_type=entity_type,
            full_name=decrypt_field(encrypted_names[entity_id]) if reveal_entities and entity_id in encrypted_names else None,
            full_name_restricted=not reveal_entities and entity_id in encrypted_names,
            role=role,
            association_status=association_status,
            confidence=confidence,
        ) for entity_id, entity_ref, entity_type, role, association_status, confidence in rows]

    associated_indicators = []
    if include_indicators:
        rows = db.execute(
            select(IncidentIndicator.indicator_id, HistoricalIndicator.indicator_type,
                   HistoricalIndicator.value_encrypted, IncidentIndicator.role)
            .join(HistoricalIndicator, HistoricalIndicator.id == IncidentIndicator.indicator_id)
            .where(IncidentIndicator.incident_id == incident_id)
            .order_by(HistoricalIndicator.indicator_type, IncidentIndicator.indicator_id)
        )
        associated_indicators = []
        for indicator_id, indicator_type, encrypted_value, role in rows:
            associated_indicators.append(IncidentIndicatorAssociation(
                indicator_id=indicator_id,
                indicator_type=indicator_type,
                value=decrypt_field(encrypted_value) if reveal_indicators else "[restricted]",
                role=role,
            ))

    associated_victims = []
    victim_association_history = []
    if include_victims:
        rows = db.execute(
            select(Victim, Branch.name)
            .join(IncidentVictim, IncidentVictim.victim_id == Victim.id)
            .outerjoin(Branch, Branch.id == Victim.branch_id)
            .where(IncidentVictim.incident_id == incident_id)
            .order_by(Victim.victim_ref)
        )
        for victim, branch_name in rows:
            if reveal_victims:
                full_name = decrypt_field(victim.full_name_encrypted)
                customer_reference = decrypt_field(victim.customer_reference_encrypted) or victim.customer_reference
            else:
                full_name = "[restricted]" if victim.full_name_encrypted else None
                customer_reference = "[restricted]" if (
                    victim.customer_reference_encrypted or victim.customer_reference_hmac or victim.customer_reference
                ) else None
            associated_victims.append(IncidentVictimAssociation(
                victim_id=victim.id,
                victim_ref=victim.victim_ref,
                full_name=full_name,
                customer_reference=customer_reference,
                branch=branch_name,
                claim_status=victim.claim_status,
                notification_status=victim.notification_status,
            ))

        association_actions = ("VICTIM_INCIDENT_ASSOCIATED", "VICTIM_INCIDENT_UNLINKED")
        incident_ref_match = or_(
            AuditLog.new_value.contains({"incident_ref": incident.incident_ref}),
            AuditLog.previous_value.contains({"incident_ref": incident.incident_ref}),
        )
        victim_history_rows = db.execute(
            select(AuditLog.record_ref, AuditLog.action, AppUser.full_name, AuditLog.occurred_at)
            .outerjoin(AppUser, AppUser.id == AuditLog.user_id)
            .where(AuditLog.record_type == "victim", AuditLog.action.in_(association_actions), incident_ref_match)
            .order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc())
            .limit(100)
        )
        victim_association_history = [
            IncidentVictimAssociationHistoryItem(
                victim_ref=victim_ref or "Unknown victim",
                action="Linked" if action == "VICTIM_INCIDENT_ASSOCIATED" else "Unlinked",
                changed_by=actor,
                changed_at=occurred_at,
            )
            for victim_ref, action, actor, occurred_at in victim_history_rows
        ]

    related_by_id: dict[uuid.UUID, tuple[str, set[str]]] = {}

    def add_related(other_id: uuid.UUID, other_ref: str, relationship: str) -> None:
        if other_id == incident_id:
            return
        if other_id not in related_by_id:
            related_by_id[other_id] = (other_ref, set())
        related_by_id[other_id][1].add(relationship)

    if include_entities:
        current_link = aliased(IncidentEntity)
        other_link = aliased(IncidentEntity)
        rows = db.execute(
            select(Incident.id, Incident.incident_ref)
            .select_from(current_link)
            .join(other_link, other_link.entity_id == current_link.entity_id)
            .join(Incident, Incident.id == other_link.incident_id)
            .where(current_link.incident_id == incident_id, other_link.incident_id != incident_id)
            .distinct()
            .limit(100)
        )
        for other_id, other_ref in rows:
            add_related(other_id, other_ref, "Shared person or organization")

    if include_indicators:
        current_link = aliased(IncidentIndicator)
        other_link = aliased(IncidentIndicator)
        rows = db.execute(
            select(Incident.id, Incident.incident_ref)
            .select_from(current_link)
            .join(other_link, other_link.indicator_id == current_link.indicator_id)
            .join(Incident, Incident.id == other_link.incident_id)
            .where(current_link.incident_id == incident_id, other_link.incident_id != incident_id)
            .distinct()
            .limit(100)
        )
        for other_id, other_ref in rows:
            add_related(other_id, other_ref, "Shared indicator")

    if include_victims:
        current_link = aliased(IncidentVictim)
        other_link = aliased(IncidentVictim)
        rows = db.execute(
            select(Incident.id, Incident.incident_ref)
            .select_from(current_link)
            .join(other_link, other_link.victim_id == current_link.victim_id)
            .join(Incident, Incident.id == other_link.incident_id)
            .where(current_link.incident_id == incident_id, other_link.incident_id != incident_id)
            .distinct()
            .limit(100)
        )
        for other_id, other_ref in rows:
            add_related(other_id, other_ref, "Shared victim record")

    if include_entities or include_indicators or include_victims:
        related = aliased(Incident)
        direct_rows = db.execute(
            select(related.id, related.incident_ref, RelatedIncident.relationship_type)
            .select_from(RelatedIncident)
            .join(related, related.id == RelatedIncident.related_incident_id)
            .where(RelatedIncident.incident_id == incident_id)
            .limit(100)
        )
        for other_id, other_ref, relationship_type in direct_rows:
            add_related(other_id, other_ref, relationship_type)

        direct_rows = db.execute(
            select(related.id, related.incident_ref, RelatedIncident.relationship_type)
            .select_from(RelatedIncident)
            .join(related, related.id == RelatedIncident.incident_id)
            .where(RelatedIncident.related_incident_id == incident_id)
            .limit(100)
        )
        for other_id, other_ref, relationship_type in direct_rows:
            add_related(other_id, other_ref, relationship_type)

    related_historical_incidents = [
        RelatedHistoricalIncident(incident_id=other_id, incident_ref=other_ref, relationship="; ".join(sorted(reasons)))
        for other_id, (other_ref, reasons) in sorted(related_by_id.items(), key=lambda item: item[1][0])[:100]
    ]

    import_event = db.scalar(
        select(AuditLog)
        .where(AuditLog.action == "INCIDENT_IMPORTED", AuditLog.record_type == "incident",
               AuditLog.record_ref == incident.incident_ref)
        .order_by(AuditLog.occurred_at.desc()).limit(1)
    )
    import_data = import_event.new_value or {} if import_event else {}
    item_fields = _item(row, import_data).model_dump()
    # Keep this projection authoritative so full-scope details preserve the
    # nullable branch name returned by the joined incident query.
    item_fields["responsible_branch"] = responsible_branch
    from app.services.organization import fraud_type_ownership, scenario_for_incident
    legacy_scenario_fields = scenario_for_incident(db, incident.fraud_scenario_id, incident.incident_date)
    legacy_scenario_fields = {key: value for key, value in legacy_scenario_fields.items() if key.startswith("fraud_scenario_")}
    type_ownership = fraud_type_ownership(db, incident.fraud_type_id, when=incident.incident_date) if incident.fraud_type_id else None
    return IncidentDetail(
        **item_fields,
        view_scope="full",
        historical_excel_registrar=incident.reporting_officer,
        fraud_category_id=incident.fraud_type_id,
        fraud_type_id=incident.fraud_subtype_id,
        **legacy_scenario_fields,
        primary_department_id=type_ownership["primary_department_id"] if type_ownership else None,
        supporting_department_ids=[item["id"] for item in type_ownership["supporting_departments"]] if type_ownership else [],
        primary_department_name=type_ownership["primary_department_name"] if type_ownership else None,
        supporting_department_names=[item["name"] for item in type_ownership["supporting_departments"]] if type_ownership else [],
        ownership_needs_review=type_ownership["needs_review"] if type_ownership else False,
        branch_id=incident.branch_id,
        incident_date=incident.incident_date,
        date_reported=incident.date_reported,
        detailed_description=incident.detailed_description,
        control_gap_identified=incident.control_gap_identified,
        amount_involved=_amount(financial.total_exposure if financial else None),
        detection_method=incident.detection_method,
        incident_location=incident.incident_location,
        external_reference=incident.external_reference,
        transaction_reference=incident.transaction_reference,
        investigation_status=incident.investigation_status,
        is_confirmed_fraud=incident.is_confirmed_fraud,
        assigned_officer=assigned,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        status_history=[
            StatusHistoryItem(
                from_status=old,
                to_status=new,
                changed_by=actor,
                changed_at=at,
                reason=reason,
            )
            for old, new, actor, at, reason in status_history_rows
        ],
        associated_victims=associated_victims,
        victim_association_history=victim_association_history,
        associated_entities=associated_entities,
        associated_indicators=associated_indicators,
        related_historical_incidents=related_historical_incidents,
    )


def _validate_type_pair(db: Session, category_id: uuid.UUID | None, subtype_id: uuid.UUID | None) -> None:
    category = db.get(FraudType, category_id) if category_id is not None else None
    if category_id is not None and (category is None or not category.is_active):
        raise HTTPException(422, "Fraud Category is not available")
    if subtype_id is None:
        return
    subtype = db.get(FraudSubtype, subtype_id)
    if subtype is None or not subtype.is_active:
        raise HTTPException(422, "Fraud Type is not available")
    if subtype.fraud_type_id is not None and subtype.fraud_type_id != category_id:
        raise HTTPException(422, "The selected Fraud Type belongs to a different Fraud Category")


def _status(db: Session, name: str) -> IncidentStatus:
    row = db.scalar(select(IncidentStatus).where(IncidentStatus.name == name, IncidentStatus.is_active.is_(True)))
    if row is None:
        raise HTTPException(422, f"Required incident status '{name}' is not configured")
    return row


def _allocate_reference(db: Session, fraud_category_id: uuid.UUID) -> str:
    """Atomically reserve a type-specific sequence in the incident transaction."""
    for _ in range(10_000):
        allocation = db.execute(
            update(FraudType)
            .where(FraudType.id == fraud_category_id, FraudType.is_active.is_(True), FraudType.code.is_not(None))
            .values(next_incident_sequence=FraudType.next_incident_sequence + 1)
            .returning(FraudType.code, FraudType.next_incident_sequence)
        ).one_or_none()
        if allocation is None:
            raise HTTPException(422, "The selected Fraud Category has no approved Incident ID code. Ask a reference administrator to configure one.")
        code, next_value = allocation
        candidate = f"WEG-{code}-{next_value - 1:03d}"
        # Historical imports can already occupy this namespace; never reuse them.
        if db.scalar(select(Incident.id).where(Incident.incident_ref == candidate)) is None:
            return candidate
    raise HTTPException(409, "Could not find an unused Incident ID sequence; contact system support")


def _registration_payload_hash(data: IncidentCreate) -> str:
    payload = data.model_dump(exclude={"registration_request_id"}, mode="json")
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def create_incident(db: Session, data: IncidentCreate, actor_id: uuid.UUID) -> IncidentDetail:
    fingerprint = _registration_payload_hash(data)
    existing = db.scalar(select(Incident).where(Incident.registration_request_id == data.registration_request_id))
    if existing is not None:
        if existing.registration_payload_hash != fingerprint:
            raise HTTPException(409, "This registration request ID was already used for different incident details")
        return _detail(db, existing.id)
    _validate_type_pair(db, data.fraud_category_id, data.fraud_type_id)
    branch = db.get(Branch, data.branch_id) if data.branch_id else None
    if data.branch_id and (branch is None or not branch.is_active):
        raise HTTPException(422, "Responsible branch is not available")
    initial_status = _status(db, "Draft" if data.action == "save" else "Submitted")
    incident = Incident(
        incident_ref=_allocate_reference(db, data.fraud_category_id),
        registration_request_id=data.registration_request_id,
        registration_payload_hash=fingerprint,
        external_reference=(data.external_reference or "").strip() or None,
        incident_date=data.date_detected,
        date_detected=data.date_detected,
        fraud_type_id=data.fraud_category_id,
        fraud_subtype_id=data.fraud_type_id,
        branch_id=data.branch_id,
        status_id=initial_status.id,
        brief_description=data.brief_description.strip(),
        detailed_description=(data.detailed_description or "").strip() or None,
        severity=data.severity,
        control_gap_identified=(data.control_gap_identified or "").strip() or None,
        fraud_channel=(data.channel or "").strip() or None,
        registered_by_id=actor_id,
        last_updated_by_id=actor_id,
        is_confirmed_fraud=False,
    )
    db.add(incident)
    db.flush()
    financial = FinancialImpact(
        incident_id=incident.id,
        currency=data.currency.upper(),
        total_exposure=data.amount_involved,
        actual_loss=data.financial_loss,
        recovered_amount=data.amount_recovered,
    )
    db.add(financial)
    db.add(
        IncidentStatusHistory(
            incident_id=incident.id,
            from_status_id=None,
            to_status_id=initial_status.id,
            changed_by_id=actor_id,
            reason="Initial registration",
        )
    )
    record_audit(
        db,
        user_id=actor_id,
        action="INCIDENT_CREATED",
        record_type="incident",
        record_ref=incident.incident_ref,
        new_value={
            "status": initial_status.name,
            "fraud_category_id": str(incident.fraud_type_id),
            "fraud_type_id": str(incident.fraud_subtype_id) if incident.fraud_subtype_id else None,
            "severity": incident.severity,
            "currency": financial.currency,
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(select(Incident).where(Incident.registration_request_id == data.registration_request_id))
        if existing is not None and existing.registration_payload_hash == fingerprint:
            return _detail(db, existing.id)
        if existing is not None:
            raise HTTPException(409, "This registration request ID was already used for different incident details") from exc
        raise HTTPException(409, "Could not allocate a unique Incident ID; please retry") from exc
    return _detail(db, incident.id)


def list_incidents(
    db: Session,
    *,
    search: str | None,
    date_from: date | None,
    date_to: date | None,
    category_id: uuid.UUID | None,
    type_id: uuid.UUID | None,
    severity: str | None,
    status_id: uuid.UUID | None,
    channel: str | None = None,
    currency: str | None = None,
    branch_id: uuid.UUID | None = None,
    branch_unassigned: bool = False,
    incomplete_imports: bool = False,
    page: int,
    page_size: int,
    sort_by: str,
    sort_order: str,
) -> IncidentPage:
    detected = func.coalesce(Incident.date_detected, Incident.incident_date)
    conds = []
    if search:
        term = f"%{search.strip()}%"
        conds.append(Incident.incident_ref.ilike(term) | Incident.brief_description.ilike(term) | Incident.external_reference.ilike(term))
    if date_from:
        conds.append(detected >= date_from)
    if date_to:
        conds.append(detected <= date_to)
    if category_id:
        conds.append(Incident.fraud_type_id == category_id)
    if type_id:
        conds.append(Incident.fraud_subtype_id == type_id)
    if severity:
        conds.append(Incident.severity == severity)
    if status_id:
        conds.append(Incident.status_id == status_id)
    if channel:
        conds.append(Incident.fraud_channel == channel)
    if currency:
        conds.append(Incident.id.in_(select(FinancialImpact.incident_id).where(FinancialImpact.currency == currency.upper())))
    if branch_id:
        conds.append(Incident.branch_id == branch_id)
    elif branch_unassigned:
        conds.append(Incident.branch_id.is_(None))
    if incomplete_imports:
        imported = exists(select(AuditLog.id).where(
            AuditLog.action == "INCIDENT_IMPORTED", AuditLog.record_type == "incident",
            AuditLog.record_ref == Incident.incident_ref,
        ))
        # The list projection already outer-joins FinancialImpact. Explicitly
        # correlate only Incident so SQLAlchemy does not also remove the inner
        # FinancialImpact FROM from this EXISTS when composing the row query.
        complete_financial = exists(select(FinancialImpact.id).where(
            FinancialImpact.incident_id == Incident.id,
            FinancialImpact.currency.is_not(None),
            FinancialImpact.actual_loss.is_not(None),
            FinancialImpact.recovered_amount.is_not(None),
        ).correlate(Incident))
        conds.extend((
            imported,
            or_(Incident.date_detected.is_(None), Incident.fraud_type_id.is_(None), Incident.fraud_subtype_id.is_(None), Incident.status_id.is_(None),
                Incident.branch_id.is_(None), Incident.control_gap_identified.is_(None), func.trim(Incident.control_gap_identified) == "",
                Incident.severity.is_(None), Incident.brief_description.is_(None), func.trim(Incident.brief_description) == "",
                ~complete_financial),
        ))

    count_stmt = select(func.count(Incident.id))
    for condition in conds:
        count_stmt = count_stmt.where(condition)
    total = db.scalar(count_stmt) or 0

    sort_columns = {
        "date_detected": detected,
        "incident_ref": Incident.incident_ref,
        "severity": Incident.severity,
        "financial_loss": FinancialImpact.actual_loss,
        "status": IncidentStatus.name,
        "created_at": Incident.created_at,
    }
    sort_col = sort_columns[sort_by]
    sort_expr = sort_col.asc() if sort_order == "asc" else sort_col.desc()
    stmt = _bundle_query()
    for condition in conds:
        stmt = stmt.where(condition)
    rows = db.execute(
        stmt.order_by(sort_expr.nulls_last(), Incident.incident_ref.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    import_data_by_ref: dict[str, dict] = {}
    refs = [row[0].incident_ref for row in rows]
    if refs:
        events = db.scalars(select(AuditLog).where(
            AuditLog.action == "INCIDENT_IMPORTED", AuditLog.record_type == "incident",
            AuditLog.record_ref.in_(refs),
        ).order_by(AuditLog.occurred_at.desc()))
        for event in events:
            if event.record_ref and event.record_ref not in import_data_by_ref:
                import_data_by_ref[event.record_ref] = event.new_value or {}
    return IncidentPage(items=[_item(row, import_data_by_ref.get(row[0].incident_ref)) for row in rows], total=total, page=page, page_size=page_size)


def get_incident(
    db: Session,
    incident_id: uuid.UUID,
    *,
    oversight: bool = False,
    include_entities: bool = False,
    reveal_entities: bool = False,
    include_indicators: bool = False,
    reveal_indicators: bool = False,
    include_victims: bool = False,
    reveal_victims: bool = False,
) -> IncidentDetail:
    return _detail(db, incident_id, oversight=oversight, include_entities=include_entities, reveal_entities=reveal_entities,
                   include_indicators=include_indicators, reveal_indicators=reveal_indicators,
                   include_victims=include_victims, reveal_victims=reveal_victims)


def update_incident(db: Session, incident_id: uuid.UUID, data: IncidentUpdate, actor_id: uuid.UUID) -> IncidentDetail:
    row = db.execute(_bundle_query().where(Incident.id == incident_id)).one_or_none()
    if row is None:
        raise _not_found()
    incident = row[0]
    financial = row[5]
    provided = data.model_dump(exclude_unset=True)

    next_category = provided.get("fraud_category_id", incident.fraud_type_id)
    next_type = provided.get("fraud_type_id", incident.fraud_subtype_id)
    if "fraud_category_id" in provided or "fraud_type_id" in provided:
        _validate_type_pair(db, next_category, next_type)

    financial_loss = provided.get("financial_loss", financial.actual_loss if financial else None)
    recovered = provided.get("amount_recovered", financial.recovered_amount if financial else None)
    if financial_loss is not None and recovered is not None and recovered > financial_loss:
        raise HTTPException(422, "Amount recovered cannot exceed financial loss")
    if "currency" in provided and not {"amount_involved", "financial_loss", "amount_recovered"}.issubset(provided):
        raise HTTPException(422, "Changing currency requires amount_involved, financial_loss, and amount_recovered in the new currency")
    next_currency = provided.get("currency", financial.currency if financial else None)
    any_amount = any(value is not None for value in (financial_loss, recovered, provided.get("amount_involved", financial.total_exposure if financial else None)))
    if any_amount and not next_currency:
        raise HTTPException(422, "Enter a currency before recording a financial amount")
    if provided.get("branch_id"):
        branch = db.get(Branch, provided["branch_id"])
        if branch is None or not branch.is_active:
            raise HTTPException(422, "Responsible branch is not available")

    audit_fields: list[str] = []
    value_mapping = {
        "date_detected": "date_detected",
        "channel": "fraud_channel",
        "fraud_category_id": "fraud_type_id",
        "fraud_type_id": "fraud_subtype_id",
        "severity": "severity",
        "brief_description": "brief_description",
        "detailed_description": "detailed_description",
        "control_gap_identified": "control_gap_identified",
        "branch_id": "branch_id",
        "external_reference": "external_reference",
    }
    for api_field, model_field in value_mapping.items():
        if api_field in provided:
            value = provided[api_field]
            if api_field in ("channel", "brief_description", "detailed_description", "external_reference") and value is not None:
                value = value.strip()
            if api_field in ("channel", "detailed_description", "external_reference"):
                value = value or None
            if api_field == "control_gap_identified":
                value = (value or "").strip() or None
            if api_field == "date_detected":
                incident.incident_date = value
            if api_field in ("fraud_category_id", "fraud_type_id"):
                value = next_category if api_field == "fraud_category_id" else next_type
            setattr(incident, model_field, value)
            audit_fields.append(api_field)

    if financial is None and any(key in provided for key in ("financial_loss", "amount_involved", "amount_recovered", "currency")):
        financial = FinancialImpact(incident_id=incident.id)
        db.add(financial)
    if "financial_loss" in provided:
        financial.actual_loss = provided["financial_loss"]
        audit_fields.append("financial_loss")
    if "amount_involved" in provided:
        financial.total_exposure = provided["amount_involved"]
        audit_fields.append("amount_involved")
    if "amount_recovered" in provided:
        financial.recovered_amount = provided["amount_recovered"]
        audit_fields.append("amount_recovered")
    if "currency" in provided:
        financial.currency = provided["currency"].upper() if provided["currency"] else None
        audit_fields.append("currency")

    if not audit_fields:
        raise HTTPException(422, "At least one editable field must be provided")
    incident.last_updated_by_id = actor_id
    record_audit(
        db,
        user_id=actor_id,
        action="INCIDENT_UPDATED",
        record_type="incident",
        record_ref=incident.incident_ref,
        previous_value={"changed_fields": audit_fields},
        new_value={"changed_fields": audit_fields},
    )
    db.commit()
    return _detail(db, incident.id)


def change_status(
    db: Session, incident_id: uuid.UUID, data: IncidentStatusChange, actor_id: uuid.UUID
) -> IncidentDetail:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise _not_found()
    target = db.get(IncidentStatus, data.status_id)
    if target is None or not target.is_active:
        raise HTTPException(422, "Incident status is not available")
    current = db.get(IncidentStatus, incident.status_id) if incident.status_id else None
    if current and current.id == target.id:
        raise HTTPException(422, "Incident already has this status")
    if current is None:
        if target.name != "Draft":
            raise HTTPException(422, "An imported incident without a recorded status must first be placed in Draft before it can be submitted or reviewed")
        incident.status_id = target.id
        incident.last_updated_by_id = actor_id
        db.add(IncidentStatusHistory(incident_id=incident.id, from_status_id=None, to_status_id=target.id,
                                     changed_by_id=actor_id, reason=data.reason.strip()))
        record_audit(db, user_id=actor_id, action="INCIDENT_STATUS_ASSIGNED", record_type="incident",
                     record_ref=incident.incident_ref, previous_value={"status": None},
                     new_value={"status": target.name}, details=data.reason.strip())
        db.commit()
        return _detail(db, incident.id)

    transitions = {
        "Submitted": {"Under Review", "Rejected"},
        "Under Review": {"Under Investigation", "Pending Approval", "Rejected"},
        "Under Investigation": {"Pending Approval", "Closed", "Rejected"},
        "Pending Approval": {"Under Investigation", "Closed", "Rejected"},
        "Closed": {"Reopened"},
        "Rejected": {"Reopened"},
        "Reopened": {"Under Review", "Under Investigation", "Rejected"},
    }
    if target.name not in transitions.get(current.name, set()):
        raise HTTPException(422, f"Status transition from {current.name} to {target.name} is not permitted")
    independent_decisions = {"Under Review", "Pending Approval", "Closed", "Rejected"}
    if target.name in independent_decisions and incident.registered_by_id == actor_id:
        raise HTTPException(403, "The registering user cannot independently review, approve, reject, or close this incident.")
    incident.status_id = target.id
    incident.last_updated_by_id = actor_id
    db.add(
        IncidentStatusHistory(
            incident_id=incident.id,
            from_status_id=current.id,
            to_status_id=target.id,
            changed_by_id=actor_id,
            reason=data.reason.strip(),
        )
    )
    record_audit(
        db,
        user_id=actor_id,
        action="INCIDENT_STATUS_CHANGED",
        record_type="incident",
        record_ref=incident.incident_ref,
        previous_value={"status": current.name},
        new_value={"status": target.name},
        details=data.reason.strip(),
    )
    db.commit()
    return _detail(db, incident.id)


def submit_incident(db: Session, incident_id: uuid.UUID, actor_id: uuid.UUID) -> IncidentDetail:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise _not_found()
    if incident.registered_by_id != actor_id:
        raise HTTPException(403, "Only the registering user may submit this draft")
    current = db.get(IncidentStatus, incident.status_id) if incident.status_id else None
    target = db.scalar(select(IncidentStatus).where(IncidentStatus.name == "Submitted", IncidentStatus.is_active.is_(True)))
    if target is None:
        raise HTTPException(409, "Submitted status is not configured")
    if current is None or current.name != "Draft":
        raise HTTPException(422, "Only a draft incident can be submitted")
    missing = []
    if not incident.date_detected:
        missing.append("Detection date")
    if not incident.fraud_type_id:
        missing.append("Fraud Category")
    if not incident.brief_description or not incident.brief_description.strip():
        missing.append("Incident brief description")
    if not incident.severity:
        missing.append("Severity")
    financial = db.scalar(select(FinancialImpact).where(FinancialImpact.incident_id == incident.id))
    if not financial or financial.currency is None:
        missing.append("Currency")
    if not financial or financial.actual_loss is None:
        missing.append("Financial loss")
    if missing:
        raise HTTPException(422, "Complete the required information before submission: " + ", ".join(missing))
    incident.status_id = target.id
    incident.last_updated_by_id = actor_id
    db.add(IncidentStatusHistory(incident_id=incident.id, from_status_id=current.id, to_status_id=target.id,
                                  changed_by_id=actor_id, reason="Submitted by registering user"))
    record_audit(db, user_id=actor_id, action="INCIDENT_SUBMITTED", record_type="incident",
                 record_ref=incident.incident_ref, previous_value={"status": current.name},
                 new_value={"status": target.name})
    db.commit()
    return _detail(db, incident.id)


def change_confirmation(
    db: Session, incident_id: uuid.UUID, data: IncidentConfirmationChange, actor_id: uuid.UUID
) -> IncidentDetail:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise _not_found()
    if incident.registered_by_id == actor_id:
        raise HTTPException(403, "The registering user cannot independently confirm or reverse the fraud decision for this incident.")
    if incident.is_confirmed_fraud == data.is_confirmed_fraud:
        raise HTTPException(422, "Incident already has this confirmation status")
    before = incident.is_confirmed_fraud
    incident.is_confirmed_fraud = data.is_confirmed_fraud
    incident.last_updated_by_id = actor_id
    record_audit(
        db,
        user_id=actor_id,
        action="INCIDENT_CONFIRMATION_CHANGED",
        record_type="incident",
        record_ref=incident.incident_ref,
        previous_value={"is_confirmed_fraud": before},
        new_value={"is_confirmed_fraud": data.is_confirmed_fraud},
        details=data.reason.strip(),
    )
    db.commit()
    return _detail(db, incident.id)


def available_channels(db: Session) -> list[str]:
    setting = db.get(SystemSetting, "incident_channels")
    if setting:
        try:
            configured = json.loads(setting.value)
            if isinstance(configured, dict):
                configured = configured.get("active", [])
            if isinstance(configured, list) and all(isinstance(value, str) for value in configured):
                return sorted({value.strip() for value in configured if value.strip()}, key=str.casefold)
        except (TypeError, json.JSONDecodeError):
            pass
    observed = set(db.scalars(
        select(Incident.fraud_channel)
        .where(Incident.fraud_channel.is_not(None), Incident.fraud_channel != "")
        .distinct()
    ))
    return sorted(observed, key=str.casefold)
