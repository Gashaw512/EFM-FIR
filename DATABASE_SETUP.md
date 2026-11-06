# EFM-FIR Database Setup

Requires PostgreSQL 14 or newer. The commands below use `psql`; on Windows see WINDOWS_SETUP.md for installation.

## 1. Create the application role and databases

Connect as the PostgreSQL superuser (usually `postgres`):

```bash
psql -U postgres
```

```sql
CREATE ROLE efm_fir_app LOGIN PASSWORD 'choose-a-strong-password';
CREATE DATABASE efm_fir OWNER efm_fir_app ENCODING 'UTF8';
-- Optional, for automated tests only (this database is dropped and rebuilt by the tests):
CREATE DATABASE efm_fir_test OWNER efm_fir_app ENCODING 'UTF8';
\q
```

The database must use UTF8 encoding. A SQL_ASCII database makes the Python driver return bytes and the application fails to start.

If your password contains special characters (`@ : / # ?`), URL-encode them in `DATABASE_URL`.

## 2. Configure the backend

```bash
cd backend
cp .env.example .env          # Windows cmd: copy .env.example .env
```

Edit `.env`:

```
DATABASE_URL=postgresql+psycopg://efm_fir_app:YOUR_PASSWORD@localhost:5432/efm_fir
JWT_SECRET=<random string of 32+ characters>
```

Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Never commit `.env`.

## 3. Run migrations

```bash
alembic upgrade head
```

This applies `0001` (initial schema) and `0002` (token revocation, last login, confirmed-fraud flag). Check the state with `alembic current`; the expected value is `0002 (head)`.

## 4. Seed reference data

```bash
python -m scripts.seed_reference_data
```

Creates the eight fraud types, nine incident sources, eight statuses, five roles, permissions, role-permission links and the placeholder Incident ID format setting. Safe to re-run.

## 5. Create the first administrator

```bash
python -m scripts.create_admin --username <name> --full-name "<Full Name>"
```

You are prompted for a password (12+ characters, upper and lower case, at least one digit). To supply it non-interactively set `EFM_ADMIN_PASSWORD` for that command only. The script refuses to run when an active administrator already exists unless `--allow-additional` is given.

## 6. Verify

Start the API (`uvicorn app.main:app --reload --port 8000`) and open `http://localhost:8000/api/health/db`. Expected response: `{"status":"ok","database":"connected"}`.

## Running the automated tests

Tests need a real PostgreSQL database and read its URL from the process environment (not from `.env`):

```bash
# Linux/macOS
export TEST_DATABASE_URL="postgresql+psycopg://efm_fir_app:YOUR_PASSWORD@localhost:5432/efm_fir_test"
# Windows PowerShell
$env:TEST_DATABASE_URL = "postgresql+psycopg://efm_fir_app:YOUR_PASSWORD@localhost:5432/efm_fir_test"

cd backend
pytest
```

Warning: the test run drops and recreates the `public` schema of that database. Never point `TEST_DATABASE_URL` at a database containing real or needed data. The role must be allowed to drop and create the schema (the database owner is).

## Future schema changes

Create a new Alembic revision (`alembic revision --autogenerate -m "description"`) and review it before applying. Do not edit migrations that have already been applied.

## Backups

Use `pg_dump -U efm_fir_app -Fc efm_fir > efm_fir.backup` and restore with `pg_restore`. Production backup and recovery procedures are to be defined with the bank's IT function.
