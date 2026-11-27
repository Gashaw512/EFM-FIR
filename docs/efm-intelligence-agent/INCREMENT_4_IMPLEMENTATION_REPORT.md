# EFM Intelligence Increment 4 — Implementation and Ownership Report

**Date:** 2026-11-27  
**Scope:** Synthetic-data MVP refinements. No live EFM-FIR, Clari5, production or UAT data was accessed.

## Product ownership map

| Capability | Authoritative owner | EFM Intelligence relationship | Data and permission boundary |
|---|---|---|---|
| Operational incident registration, review, status and details | Incident Registry (`/incidents`, `/incidents/:id`) and its existing APIs/services | Answers are not an incident editor and do not change incident records | Existing incident permissions; synthetic assistant uses only its fixed synthetic fixture |
| Persisted historical cross-record search | Historical Intelligence (`/intelligence`) | Contextual link from the synthetic assistant; its separate fixture analytics are labelled **Synthetic analytics** | Existing backend authorization and persisted-source APIs remain authoritative |
| Entity and organization profiles | People & Organizations (`/entities`) | Not duplicated; assistant may describe only fixture analytics | Existing profile protections remain unchanged |
| Victim profiles | Victim Registry (`/victims`) | Not duplicated; no sensitive victim data is included in this synthetic assistant | Existing victim permissions/masking remain unchanged |
| Reusable indicators | Existing indicator route/API and contextual profile/incident links | No additional indicator registry or assistant endpoint introduced | Existing exact-match and sensitive-value controls remain unchanged |
| Operational reporting and exports | Reports & Analytics (`/reports`) | Synthetic report preview is explicitly labeled a demo and links to the operational module | Existing report permission; demo report uses only synthetic fixture data |
| Operational dashboard | Dashboard (`/`) | No parallel operational dashboard introduced | Existing dashboard APIs and permissions unchanged |
| Department requests | No durable operational coordination engine was found in the reviewed implementation; incident officer assignment is not a task lifecycle | Existing in-memory coordination demonstration remains explicitly labelled and is not presented as operational workflow | Only fixed synthetic incident references; process-local state resets on backend restart; existing authorization remains in force |
| Synthetic assistant and fixture analysis | EFM Intelligence (`/efm-intelligence`, `/api/intelligence-demo/*`) | Primary question-and-answer experience; Python remains authoritative for calculations and evidence; local Ollama is optional | Deployment-gated synthetic endpoints; existing JWT/RBAC checks are enforced server-side |

## Changes in this increment

- The assistant is the primary workspace. Adjacent tools now use the labels **Synthetic analytics**, **Coordination demo**, and **Report demo** so they are not confused with the existing operational modules.
- Added contextual links to Historical Intelligence, Incident Registry and Reports & Analytics, gated by the corresponding existing frontend permissions. These links do not grant access; the destination APIs/routes retain their own checks.
- Clarified that the assistant covers the isolated synthetic confirmed-incident fixture. The report preview now states that operational reports remain in Reports & Analytics.
- Added a typed FastAPI response model for the existing assistant endpoint. It describes the answer, reporting period, source, deterministic calculation, citations, per-operation evidence, and model/fallback state. Optional null fields are omitted for compatibility.
- Added explicit per-response execution metadata: `model_assisted`, `plan_only`, `summary_only_fallback`, `clarification`, `not_needed`, `disabled`, `unavailable`, or `no_validated_plan`, together with `model_used` and `fallback_used` booleans. These describe the request result and are distinct from the health/readiness indicator.
- Increased only the assistant API client's bounded timeout to 185 seconds for the existing local planning and optional summary calls. No retry is automatic; the question stays in the input and a manual retry control is available after an error. A live browser walk was not performed, so the interaction has build and API test coverage only.

## Request and evidence flow

1. Authenticated frontend submits the user's question and, for a continuing short-lived conversation, its conversation UUID to `/api/intelligence-demo/query`.
2. The route checks the existing incident-view or oversight permission and verifies that the server has explicitly enabled synthetic demo mode.
3. The orchestrator resolves user-scoped ephemeral conversation context and supplies permission-filtered synthetic capabilities to the optional loopback Ollama model.
4. The model may propose a bounded structured plan. The backend validates supported capability, permission, metric, filter, period and scope constraints before execution.
5. Allow-listed Python services calculate results from fixed synthetic records. Evidence references, calculation, source and limitations originate from backend results.
6. If accepted, the model may explain only the minimized verified result. A rejected or unavailable model produces an explicitly identified deterministic path or clarification; unsupported requests do not receive invented fixture answers.
7. Backend emits a typed response. Frontend displays the backend's model/fallback status and source references; it does not generate citations or calculations.

The model has no database connection, SQL execution, record mutation, or access to production data. Local Ollama inference was not exercised during this increment.

## Runtime limitations and deferred items

- Conversation context and the last six displayed turns are ephemeral; durable conversation history is not implemented. Clearing a conversation calls the existing API and audit behavior.
- Feedback persistence is not implemented; no misleading feedback/training control was added.
- Coordination is a process-local synthetic demonstration, not durable assignment, departmental access control, SLA escalation or operational audit history.
- The demo report importer handles only approved synthetic samples; it is not a Clari5 integration. The operational report module remains separate.
- Live Ollama evaluation and an authenticated browser/responsive walkthrough remain unverified. The prior evaluation stopped before inference because available RAM was below the existing 2 GiB preflight threshold. That threshold was not changed.
- The current provider boundary returns a safe empty result for several inference failures. Consequently `no_validated_plan` intentionally groups timeout/provider/invalid-model-output/semantic-validation rejection cases; separate per-call diagnostics would require a future provider result contract and must avoid logging raw prompts or model output.
- Full integration against PostgreSQL was intentionally not run. The focused suite bypassed the repository's schema-rebuilding fixture and used fake persistence; no database connection was made.
- The repository has no frontend component test runner configured. TypeScript and production bundling passed; browser behavior remains unverified.

## Verification performed

- `backend/.venv/Scripts/python.exe -m pytest --confcutdir=tests/unit tests/unit/test_intelligence_demo.py -q -p no:cacheprovider`: **71 passed, 0 failed**, one upstream Starlette/httpx deprecation warning. This test command excludes parent `conftest.py` and does not connect to PostgreSQL.
- `frontend/npm run build`: **passed** (`tsc -b` and Vite production build). Initial sandbox execution hit `spawn EPERM`; the same build was rerun after approved elevated process execution and passed.
- Browser walkthrough, live Ollama inference, and PostgreSQL integration: **not run**.
- Python compilation for the changed API, schema and orchestrator modules: passed.
- `git diff --check`: passed (Git printed only expected Windows line-ending conversion notices and access warnings for pytest-created temporary cache directories).

