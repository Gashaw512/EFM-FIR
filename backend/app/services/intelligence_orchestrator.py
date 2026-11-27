"""Application orchestration for the synthetic EFM Intelligence assistant."""
from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.permissions import INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW
from app.services import intelligence_conversations, intelligence_workspace, local_ai
from app.services.audit import record_audit
from app.services.intelligence_capabilities import CAPABILITIES, available_capabilities, business_semantics
from app.services.intelligence_conversations import ConversationContext, ReportingPeriod
from app.services.intelligence_demo import EFM_SYNTHETIC_RECORDS
from app.services.intelligence_runtime import public_policy, runtime_policy

_LOGGER = logging.getLogger(__name__)


class ConversationUnavailable(Exception):
    """Conversation is expired or belongs to another authenticated user."""


def _choices(permissions: set[str]) -> dict:
    policy = runtime_policy()
    dimensions = {
        "categories": sorted({row["category"] for row in EFM_SYNTHETIC_RECORDS}),
        "regions": sorted({row["region"] for row in EFM_SYNTHETIC_RECORDS}),
        "departments": sorted({row["department"] for row in EFM_SYNTHETIC_RECORDS}),
        "methods": sorted({row["method"] for row in EFM_SYNTHETIC_RECORDS}),
    }
    return {
        "date_range": [min(row["date"] for row in EFM_SYNTHETIC_RECORDS).isoformat(),
                       max(row["date"] for row in EFM_SYNTHETIC_RECORDS).isoformat()],
        **dimensions,
        "capabilities": [item.key for item in available_capabilities(permissions, policy.operating_profile)],
        "business_semantics": business_semantics(permissions, policy.operating_profile, choices=dimensions),
    }


def _model_context(context: ConversationContext) -> list[dict[str, str]]:
    if not context.previous_question:
        return []
    return [{"question": context.previous_question[:500],
             "answer": (context.assistant_response_summary or "")[:700]}]


def _context_after(question: str, result: dict, previous: ConversationContext,
                   interpretation: local_ai.ContextualInterpretation | None) -> ConversationContext:
    facts = result.get("facts") if isinstance(result.get("facts"), dict) else {}
    summary = ""
    if result.get("answer_kind") not in {"unsupported", "clarification", "product_information"}:
        summary = local_ai._qualitative_summary_context({"facts": facts}).get("finding", "")[:700]
    is_analysis = result.get("answer_kind") not in {"unsupported", "clarification", "product_information"}
    if not is_analysis:
        return previous.model_copy(update={
            "previous_question": question[:500],
            "assistant_response_summary": result.get("answer", "")[:700],
        })

    plan = interpretation.parameters if interpretation else None
    active_filters: dict[str, str] = {}
    if plan:
        active_filters = {key: value for key, value in (
            ("category", plan.category), ("region", plan.region), ("department", plan.department),
            ("method", plan.method),
        ) if value}
    elif isinstance(facts.get("filters"), dict):
        active_filters = {key: value for key, value in facts["filters"].items()
                          if key in {"category", "region", "department"} and isinstance(value, str)}

    period = result.get("reporting_period") or facts.get("period") or {}
    if isinstance(period, dict) and isinstance(period.get("second"), dict):
        period = period["second"]
    if not isinstance(period, dict) or (period.get("from") is None and period.get("to") is None):
        period_model = None
    else:
        period_model = ReportingPeriod(start=period.get("from"), end=period.get("to"))
    selected_category = active_filters.get("category")
    selected_region = active_filters.get("region")
    objective = (interpretation.objective if interpretation else question)[:240]
    capability = (interpretation.capability if interpretation else None)
    return previous.model_copy(update={
        "current_objective": objective,
        "previous_question": question[:500],
        "assistant_response_summary": summary,
        "active_capability": capability,
        "active_filters": active_filters,
        "selected_period": period_model,
        "selected_category": selected_category,
        "selected_channel": None,  # Channel is not a supported analytics filter in this prototype.
        "selected_region": selected_region,
        "relevant_result_references": list(result.get("citations") or [])[:24],
    })


def _fallback(question: str, *, can_view_records: bool, ai_message: str | None = None) -> dict:
    result = intelligence_workspace.answer_non_analytics_question(question)
    if result is None:
        result = intelligence_workspace.answer_question(question, can_view_records=can_view_records)
    result["interpretation_engine"] = "Deterministic fallback"
    result["ai_fallback_reason"] = ai_message or "The local model did not return an acceptable contextual interpretation."
    return result


def _fallback_failure() -> dict:
    """Safe response when Python could not complete its deterministic fallback."""
    return {
        "answer": "I couldn't complete that analysis. Please retry or ask a supported question.",
        "answer_kind": "execution_error", "mode": "deterministic_fallback_failed",
        "mode_label": "Analysis could not be completed", "source": "Synthetic EFM-FIR fixture",
        "generated_at": datetime.now(UTC).isoformat(), "reporting_period": {"from": None, "to": None},
        "calculation": "No calculation was completed.", "facts": {},
        "interpretation": "No analytical result is available for this request.", "citations": [],
    }


def _planner_fallback_message(status: str) -> str:
    return {
        "provider_timeout": "The local model took too long. Python used the supported deterministic path.",
        "provider_error": "The local model request failed. Python used the supported deterministic path.",
        "invalid_model_output": "The local model response could not be validated. Python used the supported deterministic path.",
        "rejected_model_plan": "The proposed plan did not pass authorization or semantic validation. Python used the supported deterministic path.",
    }.get(status, "The local model was not available. Python used the supported deterministic path.")


def answer_question(*, question: str, conversation_id: UUID | None, user_id: str,
                    permissions: set[str], db: Session) -> dict:
    """Coordinate context, model proposal, deterministic execution and audit."""
    text = question.strip()
    if not text or len(text) > 500:
        raise ValueError("Enter a question of 1 to 500 characters.")
    try:
        current_id, _ = intelligence_conversations.conversations.load(user_id, conversation_id)
        with intelligence_conversations.conversations.serialize_turn(user_id, current_id):
            # Reload after acquiring the per-conversation lock so a concurrent
            # request cannot plan against a stale turn snapshot.
            _, _ = intelligence_conversations.conversations.load(user_id, current_id)
            context = intelligence_conversations.conversations.load_context(user_id, current_id)
            can_view_records = INCIDENT_VIEW in permissions
            prior_context = context if context.previous_question else None
            known = intelligence_workspace.answer_non_analytics_question(text)
            is_product_answer = bool(known and known.get("answer_kind") == "product_information")
            ai_state = None if is_product_answer else local_ai.status()
            interpretation = None
            trace = None
            planner_status = "model_not_needed" if is_product_answer else "model_unavailable"
            explanation_status = "not_attempted"
            response_status = "answer_ready"
            execution_method = "none"
            model_used = False
            fallback_used = False

            if not is_product_answer and ai_state and ai_state.get("available"):
                try:
                    with local_ai.capture_execution() as trace:
                        interpretation = local_ai.interpret_contextual_question(
                            text, choices=_choices(permissions), context=prior_context,
                        )
                except Exception as exc:
                    _LOGGER.error("Intelligence planner failed (exception_type=%s)", type(exc).__name__)
                    trace = trace or local_ai.AIExecutionTrace()
                    trace.planner_status = "provider_error"
                    interpretation = None
                planner_status = (trace.planner_status if trace and trace.planner_status else
                                  "model_used" if interpretation is not None else "rejected_model_plan")
                if interpretation is not None and interpretation.capability != "clarification":
                    planned_operations = interpretation.operations or [interpretation.parameters]
                    if any(
                        CAPABILITIES.get(operation.intent) is None
                        or not CAPABILITIES[operation.intent].allowed_for(permissions)
                        for operation in planned_operations
                    ):
                        interpretation = None
                        planner_status = "rejected_model_plan"

            if is_product_answer:
                result = known
            elif interpretation is not None and interpretation.clarification_required:
                result = intelligence_workspace.model_clarification(interpretation.clarifying_question)
                result["interpretation_engine"] = "Validated local model clarification"
                result["mode"] = "local_ai_clarification"
                result["mode_label"] = "Clarification requested; no analysis performed"
                planner_status = "model_used"
                response_status = "clarification_required"
                model_used = True
            elif interpretation is not None:
                operations = interpretation.operations or [interpretation.parameters]
                try:
                    if len(operations) > 1:
                        result = intelligence_workspace.execute_operations(operations, can_view_records=can_view_records)
                        result["interpretation_engine"] = "Validated model plan; deterministic Python calculations"
                        result["mode"] = "local_ai_multi_operation_plan"
                        result["mode_label"] = f"Model planned {len(operations)} analyses; Python calculated the results"
                    else:
                        result = intelligence_workspace.execute_plan(interpretation.parameters,
                                                                      can_view_records=can_view_records)
                        result["interpretation_engine"] = "Validated model plan; deterministic Python calculation"
                        result["mode"] = "local_ai_plan_only"
                        result["mode_label"] = "Model plan validated; Python calculated the result"
                except Exception as exc:
                    _LOGGER.error("Deterministic intelligence execution failed (exception_type=%s)", type(exc).__name__)
                    result = _fallback_failure()
                    response_status = "deterministic_fallback_failed"
                else:
                    if interpretation.prior_context_references:
                        result["context_references"] = interpretation.prior_context_references
                    evidence = {
                        "verified_answer": result["answer"],
                        "reporting_period": result["reporting_period"],
                        "calculation": result["calculation"], "facts": result["facts"],
                        "source": result["source"], "source_references": result["citations"],
                    }
                    prior_turns = _model_context(context) if prior_context else []
                    try:
                        with local_ai.capture_execution() as summary_trace:
                            summary = (local_ai.summarize(text, evidence, context=prior_turns)
                                       if prior_turns else local_ai.summarize(text, evidence))
                        explanation_status = (summary_trace.explanation_status
                                              if summary_trace.explanation_status != "not_attempted"
                                              else "rejected_model_output")
                    except Exception as exc:
                        _LOGGER.error("Intelligence explanation failed (exception_type=%s)", type(exc).__name__)
                        summary = None
                        explanation_status = "provider_error"
                    if summary:
                        result["ai_summary"] = summary
                        result["mode"] = "local_ai_query_plan_and_summary"
                        result["mode_label"] = "Local model explained verified results; Python remains authoritative"
                        explanation_status = "generated"
                    else:
                        result["ai_fallback_reason"] = "The model plan was accepted; Python results remain authoritative, but a model-written explanation was not available."
                    execution_method = "model_planned_python"
                planner_status = "model_used"
                model_used = True
            else:
                try:
                    message = ai_state.get("message") if ai_state and not ai_state.get("available") else None
                    result = _fallback(text, can_view_records=can_view_records, ai_message=message)
                except Exception as exc:
                    _LOGGER.error("Deterministic intelligence fallback failed (exception_type=%s)", type(exc).__name__)
                    result = _fallback_failure()
                    response_status = "deterministic_fallback_failed"
                if response_status != "deterministic_fallback_failed":
                    execution_method = "deterministic_fallback_used"
                    fallback_used = True
                    if result.get("answer_kind") == "unsupported":
                        response_status = "unsupported_request"
                    elif result.get("answer_kind") == "clarification":
                        response_status = "clarification_required"
                    if ai_state and ai_state.get("available"):
                        result["interpretation_engine"] = "Deterministic fallback"
                        result["ai_fallback_reason"] = _planner_fallback_message(planner_status)
                        if planner_status == "model_unavailable":
                            planner_status = trace.planner_status if trace and trace.planner_status else "rejected_model_plan"
                        if result.get("answer_kind") not in {"unsupported", "clarification", "product_information"}:
                            evidence = {"verified_answer": result["answer"],
                                        "reporting_period": result["reporting_period"],
                                        "calculation": result["calculation"], "facts": result.get("facts", {}),
                                        "source": result["source"], "source_references": result["citations"]}
                            prior_turns = _model_context(context) if prior_context else []
                            try:
                                with local_ai.capture_execution() as summary_trace:
                                    summary = (local_ai.summarize(text, evidence, context=prior_turns)
                                               if prior_turns else local_ai.summarize(text, evidence))
                                explanation_status = (summary_trace.explanation_status
                                                      if summary_trace.explanation_status != "not_attempted"
                                                      else "rejected_model_output")
                            except Exception as exc:
                                _LOGGER.error("Fallback explanation failed (exception_type=%s)", type(exc).__name__)
                                summary = None
                                explanation_status = "provider_error"
                            if summary:
                                result["ai_summary"] = summary
                                result["mode"] = "local_ai_summary_only"
                                result["mode_label"] = "Local model explained deterministic results; Python remains authoritative"
                                explanation_status = "generated"
                                model_used = True
                            elif explanation_status != "not_attempted":
                                result["ai_fallback_reason"] = "Deterministic results are available, but the optional model explanation was not accepted."

            result.setdefault("answer_kind", "analytics")
            if response_status == "answer_ready" and result.get("answer_kind") == "unsupported":
                response_status = "unsupported_request"
            if planner_status == "model_not_needed":
                explanation_status = "not_attempted"
            result["planner_status"] = planner_status
            result["response_status"] = response_status
            result["execution_method"] = execution_method
            result["explanation_status"] = explanation_status
            result["model_used"] = model_used
            result["fallback_used"] = fallback_used
            result["conversation_id"] = str(current_id)
            result["runtime"] = public_policy(runtime_policy())
            if interpretation is not None and interpretation.capability != "clarification":
                result["capability"] = interpretation.capability
                operations = interpretation.operations or [interpretation.parameters]
                result["planned_operations"] = [operation.intent for operation in operations]
            updated = _context_after(text, result, context, interpretation)
            intelligence_conversations.conversations.append(
                user_id, current_id, text, updated.assistant_response_summary or "", context=updated,
            )
            try:
                audit_user_id = UUID(user_id)
            except ValueError:
                audit_user_id = user_id  # Synthetic unit-test identities never reach a real database session.
            record_audit(db, user_id=audit_user_id, action="SYNTHETIC_INTELLIGENCE_QUERY",  # type: ignore[arg-type]
                         record_type="intelligence_demo",
                         details="Synthetic fixture query; question text and result payload not retained.")
            db.commit()
            return result
    except KeyError as exc:
        raise ConversationUnavailable(str(exc)) from None

