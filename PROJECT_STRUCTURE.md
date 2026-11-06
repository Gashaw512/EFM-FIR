# EFM-FIR Project Structure

```
EFM-FIR/
  README.md                  Overview, quick start, access-control matrix, security notes
  PROJECT_STRUCTURE.md       This file
  WINDOWS_SETUP.md           Step-by-step Windows + VS Code installation
  DATABASE_SETUP.md          PostgreSQL creation, migrations, seeding, test database
  PHASE_STATUS.md            Completed and outstanding features
  backend/                   FastAPI application (Python)
  frontend/                  React + TypeScript + Vite application
```

## backend/

| Path | Purpose |
|---|---|
| `requirements.txt` | Python dependencies |
| `.env.example` | Template for `.env` (copy it; never commit the real file) |
| `alembic.ini` | Alembic configuration |
| `pytest.ini` | Test configuration |
| `migrations/env.py` | Alembic environment; reads `DATABASE_URL` from settings |
| `migrations/versions/0001_initial_schema.py` | Initial schema (built from model metadata) |
| `migrations/versions/0002_auth_and_dashboard_support.py` | Token revocation table, `last_login_at`, `is_confirmed_fraud` |
| `app/main.py` | FastAPI app, CORS, router registration |
| `app/core/config.py` | Settings loaded from environment / `.env` |
| `app/core/security.py` | Argon2id hashing, JWT creation and validation |
| `app/core/permissions.py` | Permission catalog and role-permission matrix |
| `app/db/base.py` | SQLAlchemy base, naming convention, UUID and timestamp mixins |
| `app/db/session.py` | Engine, session factory, `get_db` dependency |
| `app/models/` | SQLAlchemy models: `access.py` (users, roles, permissions, revoked tokens), `reference.py` (fraud types, sources, statuses, branches, settings), `incident.py` (incidents, financials, history, notes, evidence metadata, audit log), `parties.py` (entities, identifiers, victims, links) |
| `app/schemas/` | Pydantic request/response models |
| `app/services/` | Business logic: `auth.py`, `users.py`, `dashboard.py`, `rbac.py`, `audit.py` |
| `app/api/` | Routers: `health.py`, `auth.py`, `users.py`, `dashboard.py`, `reference.py`; `deps.py` holds authentication and permission dependencies |
| `scripts/seed_reference_data.py` | Seeds fraud types, sources, statuses, roles, permissions (idempotent) |
| `scripts/create_admin.py` | Bootstraps the first System Administrator |
| `tests/` | Automated tests (run against a real PostgreSQL database) |

Layering: API routers (`app/api`) call services (`app/services`), which use models (`app/models`) through SQLAlchemy sessions. Authorization is enforced only in `app/api/deps.py` dependencies attached to routes.

## frontend/

| Path | Purpose |
|---|---|
| `package.json`, `package-lock.json` | Dependencies and scripts |
| `.env.example` | Optional API base URL and dev proxy target |
| `vite.config.ts` | Vite config; proxies `/api` to the backend in development |
| `tailwind.config.js`, `postcss.config.js` | Tailwind with the EFM-FIR brand colors |
| `tsconfig.json` | TypeScript configuration |
| `index.html` | Entry HTML |
| `src/main.tsx` | Application bootstrap (React Query, router, auth provider) |
| `src/App.tsx` | Route table with permission-protected routes |
| `src/lib/api.ts` | Axios client, token storage, error formatting |
| `src/lib/auth.tsx` | Authentication context (`useAuth`, `can(permission)`) |
| `src/components/` | `Layout.tsx` (sidebar, breadcrumbs, user menu), `navigation.ts`, `ProtectedRoute.tsx`, `ui.tsx` (shared UI pieces) |
| `src/pages/` | `Login`, `Dashboard`, `AdminUsers`, `SystemStatus`, `Unauthorized`, `Placeholder` |
