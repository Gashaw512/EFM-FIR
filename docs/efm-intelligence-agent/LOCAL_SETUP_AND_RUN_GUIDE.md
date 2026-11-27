# Local Setup and Run Guide

## Local synthetic demo (Windows PowerShell)

Use [Final Demo Setup Guide](FINAL_DEMO_SETUP_GUIDE.md). It creates ignored `.env.demo`, enforces loopback PostgreSQL database `efm_fir_demo`, requires the database to be empty on first setup, applies the existing migrations and seeds synthetic users using existing roles. It never reads `.env` and must not use UAT/production.

From the repository root, run once:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup-demo.ps1
```

Then start both servers and open the login page with one command:

```powershell
.\start-demo.ps1
```

Run `.\check-demo.ps1` for preflight and `.\stop-demo.ps1` to stop the two recorded demo processes. Both servers bind only to `127.0.0.1`. No authentication bypass is used.

## Test command

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m compileall -q app tests\unit
.\.venv\Scripts\python.exe -m pytest --confcutdir=tests/unit -p no:cacheprovider tests/unit/test_intelligence_demo.py -q
```

The `--confcutdir=tests/unit` exclusion is intentional: repository `backend/tests/conftest.py` can drop/rebuild the configured PostgreSQL public schema. These focused tests use an audit-only stub and do not connect to a database. Do not run broader tests without independently verifying an isolated disposable PostgreSQL target.

## Local model

AI is disabled by default and model downloads are never automatic. Follow the explicit Ollama/model install and verification steps in the final setup guide, then run `setup-demo.ps1 -EnableAI`. If AI is not available, the deterministic fallback continues and must not be described as AI-generated.
