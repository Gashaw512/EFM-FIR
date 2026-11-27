"""Application orchestration for the synthetic EFM Intelligence assistant."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.permissions import INCIDENT_VIEW, INCIDENT_OVERSIGHT_VIEW
from app.services import intelligence_conversations, intelligence_workspace, local_ai
from app.services.audit import record_audit
from app.services.intelligence_capabilities import CAPABILITIES, available_capabilities, business_semantics
from app.services.intelligence_conversations import ConversationContext, ReportingPeriod
from app.services.intelligence_demo import EFM_SYNTHETIC_RECORDS
from app.services.intelligence_runtime import public_policy, runtime_policy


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
            if not is_product_answer and ai_state and ai_state.get("available"):
                interpretation = local_ai.interpret_contextual_question(
                    text, choices=_choices(permissions), context=prior_context,
                )
                if interpretation is not None and interpretation.capability != "clarification":
                    planned_operations = interpretation.operations or [interpretation.parameters]
                    if any(
                        CAPABILITIES.get(operation.intent) is None
                        or not CAPABILITIES[operation.intent].allowed_for(permissions)
                        for operation in planned_operations
                    ):
                        interpretation = None

            if is_product_answer:
                result = known
                model_execution = "not_needed"
                model_used = False
                fallback_used = False
            elif interpretation is not None and interpretation.clarification_required:
                result = intelligence_workspace.model_clarification(interpretation.clarifying_question)
                result["interpretation_engine"] = "Ollama contextual clarification"
                result["mode"] = "local_ai_clarification"
                result["mode_label"] = f"Local AI clarification; {ai_state['model']}; no analysis performed"
                model_execution = "clarification"
                model_used = True
                fallback_used = False
            elif interpretation is not None:
                operations = interpretation.operations or [interpretation.parameters]
                if len(operations) > 1:
                    result = intelligence_workspace.execute_operations(operations, can_view_records=can_view_records)
                    result["interpretation_engine"] = "Ollama structured multi-operation plan; validated capabilities"
                    result["mode"] = "local_ai_multi_operation_plan"
                    result["mode_label"] = f"Local AI planned {len(operations)} analyses; Python-calculated results; {ai_state['model']}"
                else:
                    result = intelligence_workspace.execute_plan(interpretation.parameters,
                                                                  can_view_records=can_view_records)
                    result["interpretation_engine"] = "Ollama contextual interpretation; validated capability"
                    result["mode"] = "local_ai_plan_only"
                    result["mode_label"] = f"Local AI plan accepted; Python-calculated result; {ai_state['model']}"
                if interpretation.prior_context_references:
                    result["context_references"] = interpretation.prior_context_references
                evidence = {
                    "verified_answer": result["answer"],
                    "reporting_period": result["reporting_period"],
                    "calculation": result["calculation"], "facts": result["facts"],
                    "source": result["source"], "source_references": result["citations"],
                }
                prior_turns = _model_context(context) if prior_context else []
                summary = (local_ai.summarize(text, evidence, context=prior_turns)
                           if prior_turns else local_ai.summarize(text, evidence))
                if summary:
                    result["ai_summary"] = summary
                    result["mode"] = "local_ai_query_plan_and_summary"
                    result["mode_label"] = f"Actual local AI interpretation and explanation; {ai_state['model']}; Python remains authoritative"
                    model_execution = "model_assisted"
                    model_used = True
                    fallback_used = False
                else:
                    result["ai_fallback_reason"] = "The contextual plan was accepted, but the optional model explanation was unavailable or rejected."
                    model_execution = "plan_only"
                    model_used = True
                    fallback_used = False
            else:
                message = ai_state.get("message") if ai_state and not ai_state.get("available") else None
                result = _fallback(text, can_view_records=can_view_records, ai_message=message)
                model_execution = (
                    "disabled" if not ai_state or not ai_state.get("enabled") else
                    "unavailable" if not ai_state.get("available") else "no_validated_plan"
                )
                model_used = False
                fallback_used = True
                if ai_state and ai_state.get("available"):
                    result["interpretation_engine"] = "Deterministic validated fallback"
                    result["ai_fallback_reason"] = "No valid, authorized plan was returned; this may reflect a provider error, invalid model output, or semantic validation rejection. Python used the supported deterministic path."
                    if result.get("answer_kind") not in {"unsupported", "clarification", "product_information"}:
                        evidence = {"verified_answer": result["answer"],
                                    "reporting_period": result["reporting_period"],
                                    "calculation": result["calculation"], "facts": result.get("facts", {}),
                                    "source": result["source"], "source_references": result["citations"]}
                        prior_turns = _model_context(context) if prior_context else []
                        summary = (local_ai.summarize(text, evidence, context=prior_turns)
                                   if prior_turns else local_ai.summarize(text, evidence))
                        if summary:
                            result["ai_summary"] = summary
                            result["mode"] = "local_ai_summary_only"
                            result["mode_label"] = f"Actual local AI explanation; {ai_state['model']}; Python result remains authoritative"
                            model_execution = "summary_only_fallback"
                            model_used = True

            result.setdefault("answer_kind", "analytics")
            result["model_execution"] = model_execution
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

