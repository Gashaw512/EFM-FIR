"""Operational Intelligence endpoints; all data access remains permission checked."""
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_permission
from app.core.permissions import SYSTEM_HEALTH_MANAGE
from app.db.session import get_db
from app.schemas.operational_intelligence import (
    OperationalAiConfigUpdate, OperationalAiStatus, OperationalAiTestResult,
    OperationalQuestion, OperationalSourceStatus, OperationalSourceUpdate,
)
from app.schemas.email_delivery import EmailDeliveryConfigUpdate, EmailDeliveryStatus, EmailTestResult, TestEmailRequest
from app.services.audit import record_audit
from app.services import email_delivery
from app.services import operational_ai
from app.services import operational_agent
from app.services.ai_providers import MIN_FREE_MEMORY_BYTES, available_memory_bytes
from app.services.operational_intelligence import (
    ALLOWED_CAPABILITIES, SOURCE_KEY, save_source_config,
    source_config, source_summary, test_primary_source,
)

router = APIRouter(prefix="/intelligence", tags=["operational-intelligence"])
_LOGGER = logging.getLogger(__name__)


@router.get("/ai-model", response_model=OperationalAiStatus)
def get_operational_ai_model(_: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    return operational_ai.public_status(db)


@router.put("/ai-model", response_model=OperationalAiStatus)
def update_operational_ai_model(body: OperationalAiConfigUpdate,
        ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    current = operational_ai.load_config(db)
    updated = {**current, **body.model_dump()}
    try:
        operational_ai.validate_config(updated)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    changed_connection = any(current.get(field) != updated.get(field) for field in ("provider", "model", "service_address"))
    if changed_connection:
        updated.update(connection_state="not_tested", last_tested_at=None, last_successful_test=None, last_error=None)
    if body.enabled:
        if updated.get("connection_state") != "connected":
            raise HTTPException(409, "Check the model connection successfully before enabling AI explanations.")
        available = available_memory_bytes()
        if available is None or available < MIN_FREE_MEMORY_BYTES:
            raise HTTPException(409, "AI explanations require at least 2 GiB of available memory. The setting was not enabled.")
    previous = {key: current.get(key) for key in ("enabled", "understanding_enabled", "explanations_enabled", "provider", "model", "service_address", "response_timeout_seconds", "max_response_tokens")}
    new_value = {key: updated.get(key) for key in previous}
    operational_ai.save_config(db, updated)
    record_audit(db, user_id=ctx.user.id, action="OPERATIONAL_AI_CONFIGURATION_CHANGED", record_type="intelligence_ai_model",
        previous_value=previous, new_value=new_value,
        details="Changed the local operational model configuration; no credentials or question contents are stored.")
    db.commit()
    return operational_ai.public_status(db)


@router.post("/ai-model/test", response_model=OperationalAiTestResult)
def test_operational_ai_model(ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    try:
        result = operational_ai.test_connection(db)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    action = "OPERATIONAL_AI_CONNECTION_TEST_SUCCEEDED" if result["state"] == "connected" else "OPERATIONAL_AI_CONNECTION_TEST_FAILED"
    record_audit(db, user_id=ctx.user.id, action=action, record_type="intelligence_ai_model",
        details="Administrator tested the configured loopback Ollama service; secrets and model response content are not retained.")
    db.commit()
    return result


@router.post("/query")
def query_operational_data(body: OperationalQuestion, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    try:
        result = operational_agent.answer(db=db, question=body.question, user_id=str(ctx.user.id),
            permissions=ctx.permissions, user_category=ctx.user_category or "", conversation_id=body.conversation_id)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None
    except Exception as exc:
        _LOGGER.error("Operational Intelligence query failed (exception_type=%s)", type(exc).__name__)
        raise HTTPException(503, "Operational information is temporarily unavailable. No demonstration data was substituted.") from None
    try:
        ai_result = operational_ai.explanation(db, question=body.question, operational_result=result)
    except Exception as exc:
        _LOGGER.warning("Operational AI explanation failed safely (exception_type=%s)", type(exc).__name__)
        ai_result = {"state": "provider_error", "used": False,
                     "message": "The AI explanation was unavailable. A deterministic answer was returned."}
    result["ai_status"] = ai_result["state"]
    result["ai_used"] = bool(ai_result.get("used"))
    result["ai_explanation"] = ai_result.get("explanation")
    result["ai_status_message"] = ai_result["message"]
    record_audit(db, user_id=ctx.user.id, action="OPERATIONAL_INTELLIGENCE_QUERY", record_type="intelligence_query",
        details=f"source={SOURCE_KEY}; answer_kind={result['answer_kind']}; reporting_period={json.dumps(result['reporting_period'], separators=(',', ':'))}; model_used={result['ai_used']}; ai_status={result['ai_status']}")
    db.commit()
    return result


@router.delete("/conversation")
def clear_operational_conversation(ctx: AuthContext = Depends(get_auth_context), conversation_id: str | None = Query(default=None, max_length=64)):
    if conversation_id:
        operational_agent.clear_conversation_context(str(ctx.user.id), conversation_id)
    else:
        operational_agent.clear_user_context(str(ctx.user.id))
    return {"cleared": True}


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


@router.get("/email-delivery", response_model=EmailDeliveryStatus)
def get_email_delivery(_: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    return email_delivery.status(db)


@router.put("/email-delivery", response_model=EmailDeliveryStatus)
def update_email_delivery(body: EmailDeliveryConfigUpdate, ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    previous = email_delivery.load_config(db)
    value = body.model_dump()
    try:
        email_delivery.validate_config(value)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if not value["authentication_required"]:
        value["smtp_username"] = None
    value.update(connection_state="not_tested", last_successful_test=None)
    email_delivery.save_config(db, value)
    record_audit(db, user_id=ctx.user.id, action="EMAIL_DELIVERY_CONFIGURATION_CHANGED", record_type="email_delivery",
        previous_value={key: previous.get(key) for key in value if key not in {"connection_state", "last_successful_test"}},
        new_value={key: value[key] for key in body.model_dump()}, details="Updated non-secret TLS SMTP configuration; no credential values are stored.")
    db.commit()
    return email_delivery.status(db)


@router.post("/email-delivery/test-connection", response_model=EmailTestResult)
def test_email_connection(ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    config = email_delivery.load_config(db)
    try:
        result = email_delivery.test_connection(db)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except RuntimeError as exc:
        config.update(connection_state="unavailable")
        email_delivery.save_config(db, config)
        record_audit(db, user_id=ctx.user.id, action="EMAIL_DELIVERY_CONNECTION_TEST_FAILED", record_type="email_delivery",
            details="TLS SMTP connection/authentication check failed; secrets and server diagnostics excluded.")
        db.commit()
        raise HTTPException(503, str(exc)) from None
    config.update(connection_state="available", last_successful_test=result["checked_at"].isoformat())
    email_delivery.save_config(db, config)
    record_audit(db, user_id=ctx.user.id, action="EMAIL_DELIVERY_CONNECTION_TEST_SUCCEEDED", record_type="email_delivery",
        details="TLS SMTP connection/authentication check succeeded.")
    db.commit()
    return result


@router.post("/email-delivery/test-email", response_model=EmailTestResult)
def send_test_email(body: TestEmailRequest, ctx: AuthContext = Depends(require_permission(SYSTEM_HEALTH_MANAGE)), db: Session = Depends(get_db)):
    try:
        result = email_delivery.send_test_email(db, body.recipient)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except RuntimeError as exc:
        config = email_delivery.load_config(db)
        config.update(connection_state="unavailable")
        email_delivery.save_config(db, config)
        record_audit(db, user_id=ctx.user.id, action="EMAIL_DELIVERY_TEST_EMAIL_FAILED", record_type="email_delivery",
            details="Explicit administrator-requested test email failed; recipient and diagnostics omitted.")
        db.commit()
        raise HTTPException(503, str(exc)) from None
    config = email_delivery.load_config(db)
    config.update(connection_state="available", last_successful_test=result["checked_at"].isoformat())
    email_delivery.save_config(db, config)
    record_audit(db, user_id=ctx.user.id, action="EMAIL_DELIVERY_TEST_EMAIL_SENT", record_type="email_delivery",
        details="Explicit administrator-requested test message sent; no incident content included.")
    db.commit()
    return result
