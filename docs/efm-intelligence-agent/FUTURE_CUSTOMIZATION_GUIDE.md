# EFM Intelligence Customization Guide

## Current configuration points

- **Synthetic analytic records:** `backend/app/services/intelligence_demo.py`, constant `EFM_SYNTHETIC_RECORDS`. Keep values fictional; retain exact Decimal financial amounts and currency.
- **Assistant instructions, question templates, departments, statuses and report labels:** `backend/app/config/intelligence_demo.json`. It is loaded and shape-checked by `intelligence_demo_config.py`; public read-only values are returned to the authenticated UI. The server remains authoritative for allowed analysis plans and state transitions.
- **AI enablement/model/timeouts:** local ignored `.env.demo` values only. Settings are centralized in `backend/app/core/config.py`. AI requires `EFM_DEMO_MODE=true`, enabled configuration, loopback HTTP endpoint and actual model presence. Do not expose the Ollama API.
- **Deterministic calculations and plan execution:** `backend/app/services/intelligence_workspace.py`. This is authoritative for numerical facts; add an intent only with strict schema, explicit service implementation and calculation/source tests.
- **Local model calls and validated query schema:** `backend/app/services/local_ai.py`. Do not introduce SQL generation, arbitrary tool use, a public API provider, or model-owned citations. Source references always come from Python results.
- **Synthetic coordination lifecycle:** `backend/app/services/coordination_demo.py`. It is process-local; edits here affect only the demo behavior. Do not mistake it for persistent business workflow.
- **Report preview and assistant rendering:** `frontend/src/pages/EfmIntelligence.tsx`. Keep exact amount strings; do not use JS `Number` for financial totals. Model wording must have a distinct AI-generated label and deterministic evidence remains visible.
- **Local-only demo accounts and DB guard:** `backend/scripts/seed_intelligence_demo.py`, `validate_demo_database_scope` in `backend/app/core/config.py`, and the request middleware in `backend/app/main.py`. Do not remove the loopback and exact-database checks.

## Change process

1. Confirm the requirement with EFM/business owners; label unapproved status, department and lifecycle choices as assumptions.
2. Add synthetic-only tests first for analytics, permissions, dates, references and fallback behavior.
3. Keep role definitions unchanged unless approved. A UI hiding a feature is not authorization; protect each API endpoint.
4. Confirm source references and exact Decimal/currency behavior in deterministic tests.
5. Run focused tests, TypeScript check/build, and diff check. Database tests only use a verified disposable PostgreSQL test DB because standard fixtures rebuild `public`.
6. Update the relevant validation and limitation documents with what ran, not intended results.

## Future production pathway

Persistent coordination requires a new approved schema/workflow design and migration. Real incident retrieval requires service-side authorization before model context assembly. Institution policies need a controlled document registry and access rules. Clari5 data requires a separately authorized report import or read-only interface; this prototype only accepts synthetic example exports. Production models need artifact governance, license/security review, resource monitoring, retention, incident response and formal approvals. None of these can be enabled by changing frontend configuration alone.
