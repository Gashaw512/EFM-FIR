# EFM-FIR: Enterprise Fraud Incident Registry

Confidential - Internal Use Only. Independent registry for historical fraud incidents maintained by the Enterprise Fraud Management Division. It does not integrate with, replace, or duplicate Clari5, and contains no monitoring, blocking, or detection functionality. Use synthetic data only until the bank's IT security, architecture, data protection, and governance functions approve it.

## Status

- Foundation, authentication, role-based access control, incident registry, dashboard, reporting, reference administration, and audit viewer are implemented.
- Initial entity, victim, and historical indicator registries are implemented using migration 0005; backend workflows pass isolated PostgreSQL tests. Complete the interactive scenarios in `UAT_TEST_PLAN.md` before business sign-off.
- Alembic head: 0005. Apply migrations only through a controlled change to the intended database.

## Prerequisites

- Python 3.11+ and Node.js 20+
- PostgreSQL 14+ (a local instance for development)

## Backend setup

```bash
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate     Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env  (then edit values)
```

Create the database and a least-privilege application role in PostgreSQL:

```sql
CREATE ROLE efm_fir_app LOGIN PASSWORD 'choose-a-password';
CREATE DATABASE efm_fir OWNER efm_fir_app;
```

Set `DATABASE_URL` and `JWT_SECRET` (at least 32 random characters) in `.env`, then:

```bash
alembic upgrade head
python -m scripts.seed_reference_data          # reference data, permissions, role-permission matrix
python -m scripts.create_admin --username <name> --full-name "<Full Name>"   # prompts for a password
uvicorn app.main:app --reload --port 8000
```

`create_admin` never uses a built-in password. It reads `EFM_ADMIN_PASSWORD` if set, otherwise prompts twice without echo. It enforces the password policy (12+ characters, mixed case, a digit), refuses to run if an active System Administrator already exists (unless `--allow-additional`), and records the event in the audit log. Create all other users from the Administration page.

API docs (non-production only): http://localhost:8000/docs

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Requests to `/api` are proxied to the backend.

## Tests

```bash
cd backend
pytest
```

Tests require a real PostgreSQL database. Create an empty `efm_fir_test` database and set `TEST_DATABASE_URL` as an environment variable in your shell (it is not read from `.env`; see DATABASE_SETUP.md). The suite drops and rebuilds that database's `public` schema, runs all Alembic migrations from scratch, seeds reference data, and uses synthetic users and incidents only. Never point it at a database holding real data.

## Access control

Permissions are enforced by FastAPI dependencies on every endpoint; hiding menu items in the UI is only a convenience.

| Role | Permissions |
|---|---|
| System Administrator | incident.oversight.view, user.manage, reference.manage, audit.view |
| EFM Manager | incident.view, incident.review, report.view, export.records, masked entity/victim access, indicator.search |
| EFM Supervisor | incident.view, incident.edit, incident.review, report.view, authorized sensitive entity/victim and indicator permissions |
| EFM Officer | incident.view, incident.create, incident.edit, entity create/edit, victim create/search, indicator search/create |
| Read-Only EFM User | incident.view, report.view, masked entity access |

The matrix lives in `backend/app/core/permissions.py` and is synchronised into the database by the seed script. System Administrator incident access is restricted to redacted oversight; it does not include incident editing, export, or sensitive entity/victim access.

## Security notes

- Passwords: Argon2id. JWTs: signed, 30-minute default expiry, unique ID per token; logout revokes the token server-side.
- The browser keeps the token in `sessionStorage` (cleared when the tab closes). Moving to an httpOnly, SameSite cookie plus CSRF protection, or bank-approved SSO, is recommended before production.
- Login failures return one generic message. There is no rate limiting or lockout yet; add it at the gateway or in a later phase.
- Serve over HTTPS in any deployed environment.

## Configuration notes

- Secrets (`JWT_SECRET`, `FIELD_ENCRYPTION_KEY`, `HMAC_LOOKUP_KEY`) come from environment variables only. Never commit `.env`.
- The Incident ID format is a configurable setting; the placeholder `EFM-FRD-<year>-<sequence>` is used until the bank provides its official rule.
- Reference dropdowns use the existing database reference rows. Add or change operational values only after the bank approves them; branch lists and the official Excel template mapping must be supplied by the bank.

## Roadmap

1. Foundation, authentication, roles, dashboard, and incident registry (implemented)
2. Initial entity, victim, and historical indicator repositories (implemented; isolated DB workflow tests outstanding)
3. Complete approved reference-data lifecycle and Excel import
4. End-to-end testing, security review, and deployment preparation
