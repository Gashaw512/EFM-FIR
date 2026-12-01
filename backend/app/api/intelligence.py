"""Operational Intelligence endpoints; all data access remains permission checked."""
from datetime import datetime
import json
import logging
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_permission
from app.core.config import get_settings
from app.core.permissions import SYSTEM_HEALTH_MANAGE
from app.db.session import get_db
from app.models import SystemSetting
from app.schemas.operational_intelligence import OperationalQuestion, OperationalSourceStatus, OperationalSourceUpdate
from app.services.audit import record_audit
from app.services.operational_intelligence import (
    ALLOWED_CAPABILITIES, SETTING_KEY, SOURCE_KEY, execute_question, save_source_config,
    source_config, source_summary, test_primary_source,
)

router = APIRouter(prefix="/intelligence", tags=["operational-intelligence"])
_LOGGER = logging.getLogger(__name__)


@router.post("/query")
def query_operational_data(body: OperationalQuestion, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    try:
        result = execute_question(db=db, question=body.question, user_id=ctx.user.id,
            permissions=ctx.permissions, user_category=ctx.user_category or "")
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None
    except Exception as exc:
        _LOGGER.error("Operational Intelligence query failed (exception_type=%s)", type(exc).__name__)
        raise HTTPException(503, "Operational information is temporarily unavailable. No demonstration data was substituted.") from None
    record_audit(db, user_id=ctx.user.id, action="OPERATIONAL_INTELLIGENCE_QUERY", record_type="intelligence_query",
        details=f"source={SOURCE_KEY}; answer_kind={result['answer_kind']}; reporting_period={json.dumps(result['reporting_period'], separators=(',', ':'))}; model_used=false")
    db.commit()
    return result


@router.get("/data-sources", response_model=list[OperationalSourceStatus])
def list_sources(_: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    return [source_summary(db)]


@router.put("/data-sources/{source_id}", response_model=OperationalSourceStatus)
def update_source(source_id: str, body: OperationalSourceUpdate, ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    if source_id != SOURCE_KEY or body.source_id != SOURCE_KEY:
        raise HTTPException(404, "Intelligence source not found")
    config = source_config(db)
    capabilities = sorted(set(body.enabled_capabilities))
    if not set(capabilities).issubset(ALLOWED_CAPABILITIES):
        raise HTTPException(422, "One or more requested capabilities are not approved")
    if body.enabled and config["last_check_state"] != "available":
        raise HTTPException(409, "Test the existing EFM-FIR database connection successfully before enabling this source.")
    previous = {"enabled": bool(config["enabled"]), "enabled_capabilities": config["enabled_capabilities"]}
    new_config = {**config, "enabled": body.enabled, "enabled_capabilities": capabilities}
    save_source_config(db, new_config)
    record_audit(db, user_id=ctx.user.id, action="INTELLIGENCE_SOURCE_CONFIGURATION_CHANGED", record_type="intelligence_source",
        record_ref=SOURCE_KEY, previous_value=previous,
        new_value={"enabled": body.enabled, "enabled_capabilities": capabilities},
        details="Changed operational source availability or approved analysis capabilities.")
    db.commit()
    return source_summary(db)


@router.post("/data-sources/{source_id}/test")
def test_source(source_id: str, ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    if source_id != SOURCE_KEY:
        raise HTTPException(404, "Intelligence source not found")
    try:
        tested = test_primary_source(db)
    except Exception as exc:
        _LOGGER.error("Operational Intelligence source check failed (exception_type=%s)", type(exc).__name__)
        db.rollback()
        config = source_config(db)
        config["last_check_state"] = "unavailable"
        save_source_config(db, config)
        record_audit(db, user_id=ctx.user.id, action="INTELLIGENCE_SOURCE_CHECK_FAILED", record_type="intelligence_source",
            record_ref=SOURCE_KEY, details="Operational source connectivity check failed; exception detail excluded.")
        db.commit()
        raise HTTPException(503, "The configured EFM-FIR database could not be reached. Credentials and connection details are not displayed.") from None
    config = source_config(db)
    config["last_check_state"] = tested["state"]
    config["last_successful_check"] = tested["last_successful_check"]
    save_source_config(db, config)
    record_audit(db, user_id=ctx.user.id, action="INTELLIGENCE_SOURCE_CHECK_SUCCEEDED", record_type="intelligence_source",
        record_ref=SOURCE_KEY, details="SELECT 1 succeeded using the existing EFM-FIR database session.")
    db.commit()
    return {"state": tested["state"], "checked_at": tested["checked_at"], "source_id": SOURCE_KEY}
