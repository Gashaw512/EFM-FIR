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

To exercise duplicate-start and shutdown ownership checks without connecting to PostgreSQL, run `.scripts	ests	est-demo-lifecycle.ps1` after local demo setup. The script requires an existing port-8000 listener so it can confirm reused-process shutdown behavior; it refuses to run if `.demo-state` already exists.

Run `.\check-demo.ps1` for preflight and `.\stop-demo.ps1` to stop only processes started by the demo script. A verified existing demo backend may be reused and is not stopped. Any backend the script starts and the Vite server bind only to `127.0.0.1`. No authentication bypass is used.

## Test command

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m compileall -q app tests\unit
.\.venv\Scripts\python.exe -m pytest --confcutdir=tests/unit -p no:cacheprovider tests/unit/test_intelligence_demo.py -q
```

The `--confcutdir=tests/unit` exclusion is intentional: repository `backend/tests/conftest.py` can drop/rebuild the configured PostgreSQL public schema. These focused tests use an audit-only stub and do not connect to a database. Do not run broader tests without independently verifying an isolated disposable PostgreSQL target.

## Local model

AI is optional and model downloads are never automatic. `start-demo.ps1` starts the application even when Ollama is unavailable or RAM is below 2 GiB; the backend blocks inference and serves clearly labelled deterministic fallback where supported. An authorized System Administrator can request enablement from the Intelligence page. The server accepts enablement only after the 2 GiB memory check, loopback Ollama check, and configured-model check pass. The control reports the server's effective state after reload.

The requested demo setting is stored outside the repository at `%LOCALAPPDATA%\EFM-FIR\demo-ai-runtime.json`. Only the demo script passes this path to the demo process. It is shared by workers, survives backend restarts and `stop-demo.ps1`, and does not affect normal local startup or UAT.

## Return to the pre-demo local application

The two local databases are separate: normal local startup uses the existing `backend/.env` configuration (previously used for local `efm_fir_ap`), while demo startup explicitly loads `.env.demo` and requires loopback `efm_fir_demo`. Do not run demo setup or migrations against the normal database.

1. Run `.\stop-demo.ps1`. It stops only processes recorded as started by the demo; a reused backend is left running.
2. Close any PowerShell window in which an older demo script left environment overrides behind. Current scripts restore the process environment when they exit.
3. Open a fresh PowerShell window. From `backend`, start the normal backend with `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. It reads the normal backend `.env`; do not source `.env.demo`.
4. In a second window, from `frontend`, run `npm run dev -- --host 127.0.0.1` and open the local login page. Use the account already configured in the normal local database. Demo credentials are scoped to the demo database and are not changed.

To start the synthetic demo again, use `.\start-demo.ps1`. The guard must identify `efm_fir_demo`. Startup prints only the profile/database name and server-reported AI requested/effective state, never connection strings or secrets.
