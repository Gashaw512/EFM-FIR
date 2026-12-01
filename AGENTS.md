# EFM-FIR repository guidance

## Product and architecture

- EFM-FIR is a standalone internal fraud incident registry for authorized Enterprise Fraud Management users. It is not a monitoring or blocking system and must not integrate with, depend on, or replace Clari5.
- Preserve the current stack: FastAPI, Python, SQLAlchemy 2, PostgreSQL, Alembic, Pydantic, React, TypeScript, Vite, Tailwind, and the existing frontend component structure.
- Preserve the five existing EFM roles as initial system templates: System Administrator, EFM Manager, EFM Supervisor, EFM Officer, and Read-Only EFM User. Roles are database-backed and configurable from the application permission catalogue; do not hard-code a permanent five-role limit. Use only the two user categories `EFM` and `DEPARTMENT`, represented by role metadata and derived from a user's active role assignments (do not duplicate category on `AppUser`). Department roles must be restricted to department-scoped coordination permissions and cannot grant incident, victim, entity, indicator, or system-wide access. Backend authorization must enforce category and active department membership as well as role permissions. Protect administrative and sensitive permissions explicitly; prevent self-privilege escalation and removal/deactivation of the final effective System Administrator. Administrator oversight visibility must be represented explicitly in the permission catalog and tests; do not grant blanket access to sensitive actions.
- Treat all incident, customer, account, device, and entity information as confidential. Use synthetic data in tests and examples. Never read, print, commit, or send `.env` values or real banking records to external services.
- Use the Wegagen brand tokens centralized in `frontend/src/index.css` and `frontend/tailwind.config.js`: orange `#FF6600`, deep blue `#00334E`, slate `#64748B`, and white `#FFFFFF`. Semantic status colors are permitted for validation and incident states. Use Lucide React icons, accessible contrast, and responsive, restrained banking UI patterns. Do not add emoji, AI branding, or detective terminology.

## Change workflow

- Inspect the affected code, its callers, models, authorization dependencies, migrations, and tests before changing behavior. Do not duplicate existing functionality or delete working code without a concrete reason.
- Preserve existing records. Never recreate a database, drop tables, or run destructive SQL. Never edit an existing migration that may have been applied; make schema changes in a new Alembic revision and review generated operations.
- Keep API and frontend contracts aligned. Validate inputs at the API boundary and keep business rules in services/database constraints where appropriate.
- Protect secrets with environment configuration. Do not add secret defaults. Do not log passwords, tokens, raw sensitive identifiers, or confidential payloads.
- Financial amounts must retain their original currency and use exact decimal arithmetic. Do not combine different currencies without an approved exchange-rate methodology. Validate loss, recovery, and outstanding balance rules.
- Entity association is not proof of fraud. Preserve source, evidence, confidence, verification state, and review history as entity intelligence is implemented.
- Write synthetic automated tests for changed behavior and report exactly which checks were actually run and their results. Use the configured isolated PostgreSQL test database only; `backend/tests/conftest.py` drops and rebuilds its `public` schema. Never assume a database is safe based only on its name.
- Do not claim a feature, build, migration, or test is complete without verifying it. Record material limitations and follow the phased roadmap in `DEVELOPMENT_ROADMAP.md`.

## Current verified scope

- The implemented frontend routes include login, dashboard, incident registration/list/detail, entity and victim registries, indicator search, reports, reference data, audit trail, user administration, system status, and unauthorized access.
- Backend routes provide authentication, user administration, incidents, dashboard, entity/victim/indicator intelligence, reports, audit, reference data, and health/status checks. A route or page is not by itself a security or operational certification; verify backend permission dependencies and service behavior before changing or reporting functionality.
- The Wegagen logo is expected at `frontend/public/assets/branding/wegagen-bank-logo.png`. If owner-supplied artwork is absent, retain the neutral placeholder in `WegagenLogo.tsx`; never create or fetch substitute artwork.
- Read `TECHNICAL_AUDIT.md` and `PHASE_STATUS.md` before significant work, and update status documentation when new verification materially changes it.
