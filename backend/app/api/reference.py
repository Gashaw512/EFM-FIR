import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_any_permission, require_permission
from app.core.permissions import INCIDENT_OVERSIGHT_VIEW, INCIDENT_VIEW, REFERENCE_MANAGE
from app.db.session import get_db
from app.models import Branch, FraudSubtype, FraudType, Incident, IncidentStatus, SystemSetting
from app.services.audit import record_audit
from app.services.incidents import available_channels

router = APIRouter(prefix="/reference", tags=["reference"])
_READ = require_any_permission(INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW)


class RefItem(BaseModel):
    id: uuid.UUID
    name: str
    code: str | None = None
    description: str | None = None
    is_active: bool = True
    fraud_type_id: uuid.UUID | None = None
    can_register: bool | None = None
    subtype_count: int | None = None
    code_locked: bool | None = None


class RefCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)


class SubtypeCreate(RefCreate):
    fraud_type_id: uuid.UUID | None = None


class FraudTypeCreate(RefCreate):
    # Accept the business-facing form (WEG-SC) and the stored suffix form (SC).
    # The database and ID allocator retain only the suffix to avoid WEG-WEG-SC.
    code: str = Field(min_length=2, max_length=14, pattern=r"^[A-Za-z0-9]{2,10}$")
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        if not isinstance(value, str):
            return value
        code = value.strip().upper()
        return code[4:] if code.startswith("WEG-") else code

    @field_validator("description", mode="before")
    @classmethod
    def trim_description(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class ReferenceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    code: str | None = Field(default=None, min_length=2, max_length=14, pattern=r"^[A-Za-z0-9]{2,10}$")
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        if not isinstance(value, str):
            return value
        code = value.strip().upper()
        return code[4:] if code.startswith("WEG-") else code

    @field_validator("description", mode="before")
    @classmethod
    def trim_description(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class SubtypeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    fraud_type_id: uuid.UUID | None = None
    is_active: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class BranchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    is_active: bool | None = None

    @field_validator("name", "code", mode="before")
    @classmethod
    def clean_branch_text(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class IncidentIdPreview(BaseModel):
    configured: bool
    preview: str | None = None
    is_preview: bool = True
    message: str


class ChannelList(BaseModel):
    values: list[str] = Field(max_length=100)


class ManagedChannel(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    is_active: bool

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class ManagedChannelList(BaseModel):
    values: list[ManagedChannel] = Field(max_length=200)


class BranchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)


@router.get("/fraud-types", response_model=list[RefItem])
def fraud_types(include_inactive: bool = False, ctx: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    if include_inactive and REFERENCE_MANAGE not in ctx.permissions:
        raise HTTPException(403, "Reference administration permission is required to view inactive Fraud Categories")
    subtype_count = select(func.count(FraudSubtype.id)).where(FraudSubtype.fraud_type_id == FraudType.id).scalar_subquery()
    has_incidents = exists(select(Incident.id).where(Incident.fraud_type_id == FraudType.id))
    code_locked = (FraudType.next_incident_sequence > 1) | has_incidents
    stmt = select(FraudType, subtype_count, code_locked).order_by(FraudType.sort_order, FraudType.name)
    if not include_inactive:
        stmt = stmt.where(FraudType.is_active.is_(True))
    rows = db.execute(stmt).all()
    return [RefItem(id=row.id, name=row.name, code=row.code, description=row.description,
                    is_active=row.is_active, can_register=bool(row.code and row.is_active),
                    subtype_count=count, code_locked=locked) for row, count, locked in rows]


@router.get("/statuses", response_model=list[RefItem])
def statuses(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    rows = db.execute(select(IncidentStatus.id, IncidentStatus.name).where(IncidentStatus.is_active.is_(True)).order_by(IncidentStatus.sort_order))
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/fraud-subtypes", response_model=list[RefItem])
def fraud_subtypes(
    fraud_type_id: uuid.UUID | None = None,
    include_inactive: bool = False,
    ctx: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
):
    if include_inactive and REFERENCE_MANAGE not in ctx.permissions:
        raise HTTPException(403, "Reference administration permission is required to view inactive Fraud Types")
    stmt = select(FraudSubtype).order_by(FraudSubtype.name)
    if fraud_type_id is not None:
        stmt = stmt.where(or_(FraudSubtype.fraud_type_id.is_(None), FraudSubtype.fraud_type_id == fraud_type_id))
    if not include_inactive:
        stmt = stmt.where(FraudSubtype.is_active.is_(True))
    rows = db.scalars(stmt).all()
    return [RefItem(id=row.id, name=row.name, is_active=row.is_active, fraud_type_id=row.fraud_type_id) for row in rows]


@router.get("/channels", response_model=list[str])
def channels(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    return available_channels(db)


@router.get("/branches", response_model=list[RefItem])
def branches(include_inactive: bool = False, ctx: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    if include_inactive and REFERENCE_MANAGE not in ctx.permissions:
        raise HTTPException(403, "Reference administration permission is required to view inactive branches")
    stmt = select(Branch).order_by(Branch.name)
    if not include_inactive:
        stmt = stmt.where(Branch.is_active.is_(True))
    rows = db.scalars(stmt).all()
    return [RefItem(id=row.id, name=row.name, code=row.code, is_active=row.is_active) for row in rows]


@router.post("/branches", response_model=RefItem, status_code=201)
def create_branch(body: BranchCreate, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    name = body.name.strip()
    code = body.code.strip() if body.code else None
    if not name or db.scalar(select(Branch.id).where(func.lower(Branch.name) == name.lower())) or (code and db.scalar(select(Branch.id).where(func.lower(Branch.code) == code.lower()))):
        raise HTTPException(409, "Branch name or code is invalid or already in use")
    row = Branch(name=name, code=code)
    db.add(row)
    db.flush()
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_BRANCH_CREATED", record_type="reference", record_ref=str(row.id), new_value={"name": name, "code": code})
    db.commit()
    return RefItem(id=row.id, name=row.name)


@router.patch("/branches/{branch_id}", response_model=RefItem)
def update_branch(branch_id: uuid.UUID, body: BranchUpdate, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    row = db.get(Branch, branch_id)
    if row is None:
        raise HTTPException(404, "Branch not found")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Provide at least one branch change")
    used = db.scalar(select(Incident.id).where(Incident.branch_id == row.id).limit(1)) is not None
    if used and "name" in changes and changes["name"] != row.name:
        raise HTTPException(409, "A branch used by historical incidents cannot be renamed; deactivate it and add a replacement")
    name = changes.get("name", row.name)
    code = changes.get("code", row.code)
    if not name or db.scalar(select(Branch.id).where(func.lower(Branch.name) == name.lower(), Branch.id != row.id)):
        raise HTTPException(409, "Branch name is invalid or already in use")
    if code and db.scalar(select(Branch.id).where(func.lower(Branch.code) == code.lower(), Branch.id != row.id)):
        raise HTTPException(409, "Branch code is already in use")
    old = {key: getattr(row, key) for key in changes}
    for key, value in changes.items():
        setattr(row, key, value)
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_BRANCH_UPDATED", record_type="reference",
        record_ref=str(row.id), previous_value=old, new_value=changes)
    db.commit()
    return RefItem(id=row.id, name=row.name, code=row.code, is_active=row.is_active)


@router.post("/fraud-types", response_model=RefItem, status_code=201)
def create_fraud_type(body: FraudTypeCreate, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name or db.scalar(select(FraudType.id).where(FraudType.name.ilike(name))):
        raise HTTPException(409, "Fraud Category already exists or is invalid")
    code = body.code.strip().upper()
    if db.scalar(select(FraudType.id).where(FraudType.code == code)):
        raise HTTPException(409, "Incident ID code is already in use")
    row = FraudType(name=name, code=code, description=(body.description or "").strip() or None)
    db.add(row)
    db.flush()
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_FRAUD_CATEGORY_CREATED", record_type="reference", record_ref=str(row.id),
        new_value={"name": name, "code": code, "description": row.description})
    db.commit()
    return RefItem(id=row.id, name=row.name, code=row.code, description=row.description,
                   is_active=row.is_active, can_register=True)


@router.patch("/fraud-types/{category_id}", response_model=RefItem)
def update_fraud_category(category_id: uuid.UUID, body: ReferenceUpdate,
                          ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    row = db.get(FraudType, category_id)
    if row is None:
        raise HTTPException(404, "Fraud Category not found")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Provide a Fraud Category change")
    used = db.scalar(select(Incident.id).where(Incident.fraud_type_id == row.id).limit(1)) is not None
    if used and row.code is not None and changes.get("code", row.code) != row.code:
        raise HTTPException(409, "An Incident ID code cannot be changed after historical incidents reference this type")
    if row.next_incident_sequence > 1 and changes.get("code", row.code) != row.code:
        raise HTTPException(409, "An Incident ID code cannot change after its sequence has been used")
    name = changes.get("name", row.name)
    if not name or db.scalar(select(FraudType.id).where(func.lower(FraudType.name) == name.lower(), FraudType.id != row.id)):
        raise HTTPException(409, "Fraud Category name is invalid or already in use")
    code = changes.get("code", row.code)
    if code is not None and db.scalar(select(FraudType.id).where(FraudType.code == code, FraudType.id != row.id)):
        raise HTTPException(409, "Incident ID code is already in use")
    old = {key: getattr(row, key) for key in changes}
    for key, value in changes.items():
        setattr(row, key, value)
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_FRAUD_TYPE_UPDATED", record_type="reference",
        record_ref=str(row.id), previous_value=old, new_value=changes)
    db.commit()
    return RefItem(id=row.id, name=row.name, code=row.code, description=row.description,
                   is_active=row.is_active, can_register=bool(row.code and row.is_active))


@router.post("/fraud-subtypes", response_model=RefItem, status_code=201)
def create_fraud_subtype(body: SubtypeCreate, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    parent = db.get(FraudType, body.fraud_type_id) if body.fraud_type_id else None
    name = body.name.strip()
    if not name or (body.fraud_type_id and (parent is None or not parent.is_active)):
        raise HTTPException(422, "Select an active Fraud Category when provided and enter a Fraud Type name")
    duplicate = select(FraudSubtype.id).where(func.lower(FraudSubtype.name) == name.lower())
    duplicate = duplicate.where(FraudSubtype.fraud_type_id == parent.id if parent else FraudSubtype.fraud_type_id.is_(None))
    exists = db.scalar(duplicate)
    if exists:
        raise HTTPException(409, "Fraud Type already exists for this Fraud Category (or as an independent type)")
    row = FraudSubtype(fraud_type_id=parent.id if parent else None, name=name)
    db.add(row)
    db.flush()
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_FRAUD_TYPE_CREATED", record_type="reference", record_ref=str(row.id),
        new_value={"fraud_category_id": str(parent.id) if parent else None, "name": name})
    db.commit()
    return RefItem(id=row.id, name=row.name, is_active=row.is_active, fraud_type_id=row.fraud_type_id)


@router.patch("/fraud-subtypes/{subtype_id}", response_model=RefItem)
def update_fraud_subtype(subtype_id: uuid.UUID, body: SubtypeUpdate,
                         ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    row = db.get(FraudSubtype, subtype_id)
    if row is None:
        raise HTTPException(404, "Fraud Type not found")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Provide a Fraud Type change")
    used = db.scalar(select(Incident.id).where(Incident.fraud_subtype_id == row.id).limit(1)) is not None
    if used and changes.get("name", row.name) != row.name:
        raise HTTPException(409, "A Fraud Type used by historical incidents cannot be renamed; deactivate it and add a replacement")
    name = changes.get("name", row.name)
    next_parent_id = changes.get("fraud_type_id", row.fraud_type_id)
    parent = db.get(FraudType, next_parent_id) if next_parent_id else None
    if next_parent_id and (parent is None or not parent.is_active):
        raise HTTPException(422, "The associated Fraud Category must be active")
    duplicate = select(FraudSubtype.id).where(
        FraudSubtype.fraud_type_id == next_parent_id if next_parent_id else FraudSubtype.fraud_type_id.is_(None),
        func.lower(FraudSubtype.name) == name.lower(), FraudSubtype.id != row.id,
    )
    if not name or db.scalar(duplicate):
        raise HTTPException(409, "Fraud Type name is invalid or already used with this Fraud Category")
    old = {key: (str(getattr(row, key)) if isinstance(getattr(row, key), uuid.UUID) else getattr(row, key)) for key in changes}
    audit_changes = {key: (str(value) if isinstance(value, uuid.UUID) else value) for key, value in changes.items()}
    for key, value in changes.items():
        setattr(row, key, value)
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_FRAUD_TYPE_UPDATED", record_type="reference",
        record_ref=str(row.id), previous_value=old, new_value=audit_changes)
    db.commit()
    return RefItem(id=row.id, name=row.name, is_active=row.is_active, fraud_type_id=row.fraud_type_id)


@router.get("/fraud-types/{fraud_type_id}/incident-id-preview", response_model=IncidentIdPreview)
def incident_id_preview(fraud_type_id: uuid.UUID, _: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    row = db.get(FraudType, fraud_type_id)
    if row is None or not row.is_active:
        raise HTTPException(404, "Active Fraud Category not found")
    if not row.code:
        return IncidentIdPreview(configured=False, message="An administrator must configure an approved type code before incidents can be registered under this type.")
    sequence = row.next_incident_sequence
    for _ in range(10_000):
        candidate = f"WEG-{row.code}-{sequence:03d}"
        if db.scalar(select(Incident.id).where(Incident.incident_ref == candidate)) is None:
            return IncidentIdPreview(configured=True, preview=candidate, message="Preview only; the official ID is allocated when the incident is saved.")
        sequence += 1
    return IncidentIdPreview(configured=False, message="No available sequence preview; contact system support.")


@router.put("/channels", response_model=list[str])
def configure_channels(body: ChannelList, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    values = sorted({v.strip() for v in body.values if v.strip()})
    if any(len(value) > 100 for value in values):
        raise HTTPException(422, "Channel names must be at most 100 characters")
    if len({value.casefold() for value in values}) != len(values):
        raise HTTPException(409, "Channel names must be unique regardless of letter case")
    setting_key = "incident_channels"
    setting = db.get(SystemSetting, setting_key)
    try:
        stored = json.loads(setting.value) if setting else []
    except (TypeError, json.JSONDecodeError):
        stored = []
    if isinstance(stored, dict):
        old = stored.get("active", [])
        inactive = stored.get("inactive", [])
    else:
        old, inactive = stored, []
    old = old if isinstance(old, list) else []
    inactive = inactive if isinstance(inactive, list) else []
    inactive_by_key = {value.casefold(): value for value in inactive if isinstance(value, str)}
    old_by_key = {value.casefold(): value for value in old if isinstance(value, str)}
    new_keys = {value.casefold() for value in values}
    for channel_key, value in old_by_key.items():
        if channel_key not in new_keys:
            inactive_by_key[channel_key] = value
    for value in values:
        inactive_by_key.pop(value.casefold(), None)
    if setting is None:
        setting = SystemSetting(key=setting_key, value=json.dumps({"active": values, "inactive": sorted(inactive_by_key.values(), key=str.casefold)}), description="Approved incident detection channel values")
        db.add(setting)
    else:
        setting.value = json.dumps({"active": values, "inactive": sorted(inactive_by_key.values(), key=str.casefold)})
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_CHANNELS_UPDATED", record_type="reference", record_ref=setting_key,
                 previous_value={"values": old}, new_value={"values": values})
    db.commit()
    return values


@router.get("/channels/manage", response_model=ManagedChannelList)
def managed_channels(ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    setting = db.get(SystemSetting, "incident_channels")
    if setting is None:
        active = available_channels(db)
        inactive: list[str] = []
    else:
        try:
            stored = json.loads(setting.value)
        except (TypeError, json.JSONDecodeError):
            stored = []
        if isinstance(stored, dict):
            active = stored.get("active", [])
            inactive = stored.get("inactive", [])
        else:
            active, inactive = stored, []
    if not isinstance(active, list):
        active = []
    if not isinstance(inactive, list):
        inactive = []
    rows = [ManagedChannel(name=value, is_active=True) for value in active if isinstance(value, str) and value.strip()]
    rows.extend(ManagedChannel(name=value, is_active=False) for value in inactive if isinstance(value, str) and value.strip())
    return ManagedChannelList(values=sorted(rows, key=lambda item: (not item.is_active, item.name.casefold())))


@router.put("/channels/manage", response_model=ManagedChannelList)
def update_managed_channels(body: ManagedChannelList, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    values = [ManagedChannel(name=item.name.strip(), is_active=item.is_active) for item in body.values]
    if any(not item.name for item in values):
        raise HTTPException(422, "Channel names cannot be blank")
    if len({item.name.casefold() for item in values}) != len(values):
        raise HTTPException(409, "Channel names must be unique regardless of letter case")
    active = sorted({item.name for item in values if item.is_active}, key=str.casefold)
    inactive = sorted({item.name for item in values if not item.is_active}, key=str.casefold)
    key = "incident_channels"
    setting = db.get(SystemSetting, key)
    try:
        old = json.loads(setting.value) if setting else []
    except (TypeError, json.JSONDecodeError):
        old = []
    serialized = {"active": active, "inactive": inactive}
    if setting is None:
        setting = SystemSetting(key=key, value=json.dumps(serialized), description="Approved incident detection channel values")
        db.add(setting)
    else:
        setting.value = json.dumps(serialized)
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_CHANNELS_UPDATED", record_type="reference", record_ref=key,
                 previous_value={"values": old}, new_value=serialized)
    db.commit()
    return ManagedChannelList(values=sorted(values, key=lambda item: (not item.is_active, item.name.casefold())))
