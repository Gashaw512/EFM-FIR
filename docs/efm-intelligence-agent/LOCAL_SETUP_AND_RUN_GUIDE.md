# Local Setup and Run Guide

## Prerequisites

Use the repository's supported Python environment and Node.js/npm setup. The backend uses the existing EFM-FIR `.env`, PostgreSQL configuration, and sensitive-data key checks. Do not copy secrets into this guide or commit `.env`. The prototype itself does not add or migrate tables, but the main application may need its normal local database for authentication and audit.

## Windows PowerShell

From the repository root, in separate terminals:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

```powershell
Set-Location frontend
npm run dev -- --host 127.0.0.1
```

The existing Vite configuration proxies API traffic to the local FastAPI backend. Use the existing login page and an authorized development user. No demo authentication bypass or synthetic account was introduced.

## Synthetic-only tests

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m compileall -q app tests\unit
.\.venv\Scripts\python.exe -m pytest --confcutdir=tests/unit -p no:cacheprovider tests/unit/test_intelligence_demo.py -q
```

The `--confcutdir=tests/unit` exclusion is intentional: repository `backend/tests/conftest.py` can drop/rebuild the configured PostgreSQL public schema. These unit/API tests use an audit-only in-memory stub and do not connect to a database. Do not run the broader suite unless its database target has been independently verified disposable.

## Optional local model

See [AI Configuration Guide](AI_CONFIGURATION_GUIDE.md). AI is disabled by default. Deterministic analytics and the demonstration continue to work without Ollama.
