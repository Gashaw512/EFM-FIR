# EFM Intelligence — Current Synthetic Architecture

**Status:** Implemented as a synthetic-only development-branch increment; not approved for production.  
**Scope:** Typed conversational context and server-side orchestration, plus the initial deployment-policy, capability registry, and Ollama provider boundaries. No persistent conversation/coordination schema, new role, production data source, or Clari5 integration.

## Increment 5 execution lifecycle and resource gate

The API now reports independent typed axes: `planner_status` (including model unavailable, timeout, provider error, invalid output and rejected plan), `response_status` (answer, unsupported, clarification or fallback failure), `execution_method`, `explanation_status`, and booleans for actual model/fallback contribution. A model plan is not an answer: the backend must validate it, Python calculates, and only accepted optional wording is shown as local-model interpretation. A rejected proposal followed by deterministic success is explicitly a fallback result.

The local inference gate now also checks OS-available physical memory before any Ollama generation. It uses a fixed 2 GiB minimum; unknown memory fails closed. The model status endpoint distinguishes installed/reachable from inference-available. On 27 November 2026, the initial status request reached the configured endpoint/model, while available memory measured 0.75 GiB and later 0.69 GiB; both were below threshold, blocking inference. No generation occurred. See [Increment 5 acceptance report](INCREMENT_5_ACCEPTANCE_REPORT.md) for exact verification scope and limitations.

## Phase 1 semantic-planning extension (synthetic only)

`intelligence_capabilities.py` now separates business terminology, metric definitions, dimension definitions, executable capabilities and source definitions. Definitions describe meaning, aliases, source identity, calculation method, compatible dimensions/filters, existing permissions, period/currency behavior, evidence, limitations and synthetic profile availability. They contain no calculation implementation. The deterministic workspace remains the sole calculator. API metadata includes only permitted capabilities, dimensions, metrics and source definitions; the planner receives permission-filtered semantic definitions and fixture's allowed values.

Financial measures are explicitly distinct. Only recorded financial loss is available in this fixture and is summed with `Decimal` by original currency. Amount involved, recovered amount and outstanding loss are marked unavailable because the fixture lacks verified fields/approved calculation. A generic “exposure” request is not mapped to loss. Missing fields are not treated as zero.

The contextual planner now requires an objective type, selected metric identifiers and a short `supporting_text` for every operation. Supporting text must occur verbatim in the current request or the preceding user question for a validated continuation, and must match an alias for the selected capability. The service checks the capability allowlist, filters, metric compatibility, exact filter values, explicit date ranges, configured business date, operation count, shared scope and conversation transitions before Python execution. A valid JSON shape alone is not acceptance. Unknown, unavailable, ungrounded, unauthorized or unsupported operations are rejected to the separately labelled deterministic fallback/clarification path.

The synthetic fixture evaluation harness is `backend/scripts/evaluate_intelligence_model.py`, with cases in `backend/tests/fixtures/intelligence_evaluation_cases.json`. It calls only a configured loopback Ollama endpoint and synthetic in-memory choices; it never connects to PostgreSQL or loads incident records. It performs a RAM preflight and does not download a model. The 27 November 2026 attempt detected the existing `qwen3.5:0.8b` model but did not infer because available RAM was 0.62 GiB, below the harness's 2 GiB threshold. Consequently actual model planning accuracy and latency remain unmeasured.

Reporting dates use `BUSINESS_TIMEZONE` (default `Africa/Addis_Ababa`) through `business_time.py`, rather than the Windows/Linux host timezone. This default is a development assumption; the bank business owner must confirm the timezone before operational use.

## Request flow

```text
Authenticated React workspace
        │ POST /api/intelligence-demo/query (question + optional conversation UUID)
        ▼
Existing FastAPI authentication and incident-view permission check
        ▼
Intelligence orchestrator
  ├─ owner-scoped ephemeral context (bounded and serialized per conversation)
  ├─ optional local-model contextual interpretation (strict Pydantic schema)
  ├─ allowlist and contextual validation
  ├─ existing Python analytics over the fixed synthetic fixture
  ├─ optional local-model explanation from minimized calculated evidence
  └─ safe audit metadata; no raw question or result payload
        ▼
Existing response contract: verified answer, reporting period, method, citations,
interpretation/fallback label, timestamp and conversation UUID
```

The other synthetic endpoints pass through a deployment-derived runtime gate. They are enabled only when explicit local demo mode is active and the deployment environment is not production. The client cannot select or alter an operating profile. With the gate closed, the `/api/intelligence-demo/*` surface is unavailable; other EFM-FIR APIs keep their independent existing behavior.

`intelligence_capabilities.py` is the current allowlist of existing synthetic analytics, including source, permission set, filter dimensions and evidence description. The API exposes only metadata applicable to the caller's existing grants. The orchestrator supplies the same filtered capability keys to contextual interpretation and rechecks the selected capability before calculation.

`ai_providers.py` defines the provider protocol and current Ollama implementation. It reports endpoint/model availability and a short model digest identifier, applies the existing request timeout, disallows concurrent generations above one, and has no database/session access. `local_ai.py` selects this provider only for the currently supported Ollama identifier; provider credentials/configuration remain server-side. A health digest is not equivalent to a formally approved model registry or license record.

The local model proposes an ordered plan of up to six existing analytics operations and bounded parameters. All operations in one plan must share the same filter and reporting-period scope; each operation must be supported by wording in the current request (or be the validated active capability in a follow-up). Duplicate, unrequested, over-limit, out-of-permission, or inconsistent operations are rejected. The server executes approved operations independently in Python and returns per-operation evidence, source references, calculations, and limitations. The model has no tool execution, database connection, SQL, Python, shell, incident mutation, or authorization responsibility. If the model is unavailable or its proposal is rejected, the existing deterministic supported-intent path remains available and labels the fallback.

Relative windows such as “over the last six months” are resolved by Python with bounded calendar arithmetic and the server date, then the model-proposed dates are checked against that exact interval. The source fixture can contain no records for part of the requested interval; the response continues to show the requested reporting window and cites only available matching records.

## Typed, bounded context

`ConversationContext` and `ConversationTurn` are Pydantic models with forbidden extra fields. The context contains a UUID, short objective, prior question, bounded response summary, allowlisted capability, bounded filters, optional reporting period, optional category/channel/region, up to 24 synthetic record references, and timestamps. References must use the synthetic fixture prefixes. Context is kept in process memory, owned by the authenticated user, capped by conversation/turn limits, expires after 30 idle minutes, and is deleted on an explicit clear request. Per-conversation locking prevents concurrent turns from planning against stale state.

The model receives only the latest bounded context needed for a follow-up. It does not receive a general conversation transcript, raw database content, or unrestricted records. Current-turn evidence is required for a new objective; a continuation can retain only validated prior filters or references. Unsupported, causal, ambiguous, or scope-expanding requests abstain or ask a validated clarification.

## Authorization and audit

The existing endpoint requires the existing incident-view or explicit oversight permission. It does not add or broaden roles. Record-level references are included only where the existing record-view permission allows them; oversight-only access remains aggregate. Conversation identifiers are user-scoped, and a foreign/expired identifier is not readable. Audit records identify the synthetic query action without retaining the question or answer payload.

## Explicit limitations

- Context is process-local and disappears on restart; multiple workers would not share it. The current deployment pattern for this feature must use one process until an approved shared store is designed.
- Channel is represented in the type but is not an active analytics filter in this prototype.
- Model behavior is not guaranteed; validation and deterministic fallback are authoritative.
- This is synthetic demo behavior only. No live EFM-FIR retrieval, Clari5, institutional document retrieval, or production authorization model is added.
- A future persistent conversation store requires a separate privacy, retention, access, migration, and audit decision.
