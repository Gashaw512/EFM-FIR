import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_any_permission, require_permission
from app.core.permissions import INCIDENT_OVERSIGHT_VIEW, INCIDENT_VIEW, REFERENCE_MANAGE
from app.db.session import get_db
from app.models import Branch, FraudSubtype, FraudType, IncidentStatus, SystemSetting
from app.services.audit import record_audit
from app.services.incidents import available_channels

router = APIRouter(prefix="/reference", tags=["reference"])
_READ = require_any_permission(INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW)


class RefItem(BaseModel):
    id: uuid.UUID
    name: str


class RefCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)


class SubtypeCreate(RefCreate):
    fraud_type_id: uuid.UUID


class ChannelList(BaseModel):
    values: list[str] = Field(max_length=100)


class BranchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)


@router.get("/fraud-types", response_model=list[RefItem])
def fraud_types(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    rows = db.execute(select(FraudType.id, FraudType.name).where(FraudType.is_active.is_(True)).order_by(FraudType.sort_order, FraudType.name))
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/statuses", response_model=list[RefItem])
def statuses(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    rows = db.execute(select(IncidentStatus.id, IncidentStatus.name).where(IncidentStatus.is_active.is_(True)).order_by(IncidentStatus.sort_order))
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/fraud-subtypes", response_model=list[RefItem])
def fraud_subtypes(
    fraud_type_id: uuid.UUID,
    _: AuthContext = Depends(_READ),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(FraudSubtype.id, FraudSubtype.name)
        .where(FraudSubtype.fraud_type_id == fraud_type_id, FraudSubtype.is_active.is_(True))
        .order_by(FraudSubtype.name)
    )
    return [RefItem(id=i, name=n) for i, n in rows]


@router.get("/channels", response_model=list[str])
def channels(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    return available_channels(db)


@router.get("/branches", response_model=list[RefItem])
def branches(_: AuthContext = Depends(_READ), db: Session = Depends(get_db)):
    rows = db.execute(select(Branch.id, Branch.name).where(Branch.is_active.is_(True)).order_by(Branch.name))
    return [RefItem(id=i, name=n) for i, n in rows]


@router.post("/branches", response_model=RefItem, status_code=201)
def create_branch(body: BranchCreate, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    name = body.name.strip()
    code = body.code.strip() if body.code else None
    if not name or db.scalar(select(Branch.id).where(Branch.name.ilike(name))) or (code and db.scalar(select(Branch.id).where(Branch.code.ilike(code)))):
        raise HTTPException(409, "Branch name or code is invalid or already in use")
    row = Branch(name=name, code=code)
    db.add(row)
    db.flush()
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_BRANCH_CREATED", record_type="reference", record_ref=str(row.id), new_value={"name": name, "code": code})
    db.commit()
    return RefItem(id=row.id, name=row.name)


@router.post("/fraud-types", response_model=RefItem, status_code=201)
def create_fraud_type(body: RefCreate, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name or db.scalar(select(FraudType.id).where(FraudType.name.ilike(name))):
        raise HTTPException(409, "Fraud category already exists or is invalid")
    row = FraudType(name=name)
    db.add(row)
    db.flush()
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_FRAUD_CATEGORY_CREATED", record_type="reference", record_ref=str(row.id), new_value={"name": name})
    db.commit()
    return RefItem(id=row.id, name=row.name)


@router.post("/fraud-subtypes", response_model=RefItem, status_code=201)
def create_fraud_subtype(body: SubtypeCreate, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    parent = db.get(FraudType, body.fraud_type_id)
    name = body.name.strip()
    if parent is None or not parent.is_active or not name:
        raise HTTPException(422, "Select an active fraud category and provide a subtype name")
    exists = db.scalar(select(FraudSubtype.id).where(FraudSubtype.fraud_type_id == parent.id, FraudSubtype.name.ilike(name)))
    if exists:
        raise HTTPException(409, "Fraud type already exists under this category")
    row = FraudSubtype(fraud_type_id=parent.id, name=name)
    db.add(row)
    db.flush()
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_FRAUD_TYPE_CREATED", record_type="reference", record_ref=str(row.id), new_value={"category_id": str(parent.id), "name": name})
    db.commit()
    return RefItem(id=row.id, name=row.name)


@router.put("/channels", response_model=list[str])
def configure_channels(body: ChannelList, ctx: AuthContext = Depends(require_permission(REFERENCE_MANAGE)), db: Session = Depends(get_db)):
    values = sorted({v.strip() for v in body.values if v.strip()})
    if any(len(value) > 100 for value in values):
        raise HTTPException(422, "Channel names must be at most 100 characters")
    key = "incident_channels"
    setting = db.get(SystemSetting, key)
    old = json.loads(setting.value) if setting else []
    if setting is None:
        setting = SystemSetting(key=key, value=json.dumps(values), description="Approved incident detection channel values")
        db.add(setting)
    else:
        setting.value = json.dumps(values)
    record_audit(db, user_id=ctx.user.id, action="REFERENCE_CHANNELS_UPDATED", record_type="reference", record_ref=key,
                 previous_value={"count": len(old)}, new_value={"count": len(values)})
    db.commit()
    return values
