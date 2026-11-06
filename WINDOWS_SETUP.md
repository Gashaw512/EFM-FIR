# EFM-FIR Windows and VS Code Setup

Tested layout: Windows 10/11, PowerShell, Visual Studio Code. Use synthetic data only.

## 1. Install prerequisites

1. **Python 3.11 or newer** from https://www.python.org/downloads/windows/. On the first installer screen tick **Add python.exe to PATH**. Verify in a new PowerShell window: `python --version`.
2. **Node.js 20 LTS or newer** from https://nodejs.org. Verify: `node --version` and `npm --version`.
3. **PostgreSQL 14 or newer** from https://www.postgresql.org/download/windows/. During installation set a password for the `postgres` user, keep port `5432`, and keep Command Line Tools selected. Add `C:\Program Files\PostgreSQL\16\bin` (adjust the version number) to your PATH if `psql --version` is not found.
4. **Visual Studio Code** from https://code.visualstudio.com.
5. **Git** is optional (https://git-scm.com).

Install these VS Code extensions: *Python* (Microsoft), *Pylance*, *ESLint* (optional), *Tailwind CSS IntelliSense* (optional).

## 2. Unpack and open the project

1. Extract `EFM-FIR-Phase-2.zip` to a short path without spaces, for example `C:\Projects\EFM-FIR`.
2. In VS Code choose File > Open Folder and select `C:\Projects\EFM-FIR`.
3. Open a terminal with Terminal > New Terminal (PowerShell). If script execution is blocked later, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 3. Create the database

Follow DATABASE_SETUP.md, section 1, using the `SQL Shell (psql)` from the Start menu or:

```powershell
psql -U postgres
```

## 4. Backend setup

```powershell
cd C:\Projects\EFM-FIR\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
notepad .env
```

In `.env` set `DATABASE_URL` (your `efm_fir_app` password) and `JWT_SECRET` (32+ random characters; generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`).

In VS Code press Ctrl+Shift+P, choose **Python: Select Interpreter**, and pick `.\backend\.venv\Scripts\python.exe`.

Then, with the virtual environment still active:

```powershell
alembic upgrade head
python -m scripts.seed_reference_data
python -m scripts.create_admin --username admin.user --full-name "Administrator Name"
uvicorn app.main:app --reload --port 8000
```

Leave this terminal running. Check http://localhost:8000/api/health/db in a browser; it should show `"database":"connected"`.

## 5. Frontend setup

Open a second terminal (Terminal > New Terminal):

```powershell
cd C:\Projects\EFM-FIR\frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in with the administrator you created. The Vite dev server forwards `/api` requests to port 8000, so no extra frontend configuration is needed.

## 6. Run the tests

In the backend terminal (virtual environment active):

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://efm_fir_app:YOUR_PASSWORD@localhost:5432/efm_fir_test"
pytest
```

This requires the `efm_fir_test` database from DATABASE_SETUP.md and drops and rebuilds its schema. Do not use a database with data you need.

## 7. Build the frontend for production (optional)

```powershell
cd C:\Projects\EFM-FIR\frontend
npm run build
```

Output is written to `frontend\dist`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `python` not found | Reinstall Python with "Add to PATH" ticked, or open a new terminal |
| `Activate.ps1 cannot be loaded` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `psql` not recognised | Add the PostgreSQL `bin` folder to PATH |
| `password authentication failed` | Check the password in `DATABASE_URL`; URL-encode special characters |
| `JWT_SECRET must be set` on login | Set a 32+ character `JWT_SECRET` in `backend\.env` and restart uvicorn |
| Port 8000 or 5173 in use | Stop the other program, or change the port (`--port`, and `VITE_DEV_API_TARGET` in `frontend\.env`) |
| Frontend shows "Cannot reach the server" | Make sure uvicorn is running on port 8000 |
