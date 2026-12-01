# EFM Intelligence — Increment 5 Stabilization and Acceptance

**Date:** 27 November 2026  
**Branch:** `feature/efm-intelligence-platform-foundation`  
**Overall classification:** **Blocked by infrastructure**

## Scope and product ownership

Increment 5 stabilized the existing synthetic-data assistant; it did not add a second registry, reporting engine, or coordination service.

| Capability | Authoritative owner | EFM Intelligence relationship |
|---|---|---|
| Fraud incident registration and review | Incident Registry | Reads no live records in this synthetic profile. |
| Historical incident browsing and established relationship search | Historical Intelligence | Assistant can summarize its own synthetic fixture; contextual navigation points to the existing module. |
| Existing operational reports | Reports & Analytics | Intelligence report generation remains a synthetic demonstration and does not replace the reports module. |
| Natural-language analysis and evidence synthesis | EFM Intelligence | Uses the synthetic fixture and validated plans. |
| Departmental coordination | Existing synthetic coordination demonstration only | Process-local, non-durable, and not a production case-management workflow. |

These distinctions and the remaining synthetic scope were verified in source and are not a claim of live-data integration.

## Changes

- Replaced the prior broad model/fallback classification with separate response fields: `planner_status`, `response_status`, `execution_method`, `explanation_status`, `model_used`, and `fallback_used`.
- A successful model plan is marked used only after semantic and authorization checks. Python remains the sole calculation executor. A rejected/invalid plan can lead to a supported deterministic answer, but the response says the plan was rejected and fallback was used. Unsupported questions and clarification are separate answer outcomes. Deterministic failure returns a safe, non-sensitive error response.
- Ollama transport calls classify timeout, transport/provider failure, and empty/invalid content. The adapter remains loopback-only, bounded to one concurrent inference, timeout-bounded, has no retry loop, and logs no prompts or model text.
- The 2 GiB free-memory preflight is now applied to runtime inference as well as evaluation. If memory is below the threshold or cannot be verified, the model is not called. The threshold was not changed.
- The synthetic evaluation harness separately records the model's structured proposal, backend-validated plan, deterministic execution metadata, and per-check denominators. It expressly does not claim to test final user-facing API answers.
- The Intelligence page presents execution method and planner/answer status without claiming a model produced an answer merely because Ollama is configured or installed.

## Status contract and interpretation

`planner_status` reports the planner path: `model_not_needed`, `model_used`, `model_unavailable`, `provider_timeout`, `provider_error`, `invalid_model_output`, or `rejected_model_plan`.

`response_status` reports the answer outcome: `answer_ready`, `unsupported_request`, `clarification_required`, or `deterministic_fallback_failed`.

`execution_method` reports `model_planned_python`, `python_analytics`, `deterministic_fallback_used`, or `none`. `explanation_status` independently reports whether an optional model-written explanation was generated or why it was not accepted. The booleans state actual model/fallback contribution. These axes are intentionally separate: a planner may be rejected while fallback succeeds, and a deterministic result may be returned without any model contribution.

Provider is not retried automatically. A timeout or malformed result does not suppress a supported deterministic fallback. Raw exception details, prompts, credentials, and sensitive data are not returned to the UI.

## Verification results

| Check | Result |
|---|---|
| Safe backend unit suite (`--confcutdir=tests/unit tests/unit`) | **88 passed, 0 failed**, 1 Starlette/httpx deprecation warning. No DB was connected. |
| Python compilation of changed services/schema/evaluation harness | Passed. |
| TypeScript and production frontend build (`npm run build`) | Passed; Vite transformed 2,311 modules. Initial sandbox run failed to spawn esbuild (`EPERM`); rerun with approved execution succeeded. |
| `git diff --check` | Passed (line-ending notices only). |
| Actual Ollama/model presence | Initial loopback provider status request reported the existing endpoint and configured model available. This establishes presence/reachability only, not quality. |
| Actual model evaluation | **Not run.** Memory preflight measured 0.75 GiB, then 0.69 GiB on the final harness invocation vs 2.0 GiB minimum; final harness exited 2 before contacting Ollama. No questions were sent to the model. |
| Authenticated browser journey | Not verified; no approved browser session/test account was available in this execution. |
| PostgreSQL integration/context persistence | Not verified; DB-backed tests were intentionally not run because the root fixture drops/rebuilds schema and no disposable DB was independently verified. |
| Live production, Clari5 or external AI | Not accessed. |

The backend suite is unit/API logic with synthetic records and test doubles; it is not runtime browser or database end-to-end evidence. No test was reported as a live-model test.

## Files changed

- `backend/app/services/ai_providers.py`
- `backend/app/services/local_ai.py`
- `backend/app/services/intelligence_orchestrator.py`
- `backend/app/schemas/intelligence.py`
- `backend/scripts/evaluate_intelligence_model.py`
- `backend/tests/unit/test_intelligence_demo.py`
- `frontend/src/pages/EfmIntelligence.tsx`
- `PHASE_STATUS.md`
- `docs/efm-intelligence-agent/README.md`
- `docs/efm-intelligence-agent/ARCHITECTURE.md`
- `docs/efm-intelligence-agent/AI_EVALUATION_RESULTS.md`
- `docs/efm-intelligence-agent/DEVELOPMENT_AND_TESTING.md`
- `docs/efm-intelligence-agent/INCREMENT_5_ACCEPTANCE_REPORT.md`

No database schema, migration, role, permission, production configuration, external integration, or deployment was changed. No commit or push was made.

## Acceptance decision and remaining limitations

**MVP acceptance is blocked by infrastructure.** The safe model-memory preflight blocks actual inference on this host. Authenticated browser acceptance, user isolation in a running multi-user process, and PostgreSQL-backed flows remain unverified. The synthetic deterministic assistant and mocked provider/orchestration paths have passing automated coverage, but that does not satisfy the requested end-to-end acceptance journey.

To proceed, free at least 2 GiB of physical memory and rerun the existing synthetic evaluation, then run a browser walkthrough with approved synthetic accounts and an independently verified disposable PostgreSQL database. Keep production data, Clari5, public AI services, and deployment out of scope.
