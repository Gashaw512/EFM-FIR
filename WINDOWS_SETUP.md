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

In `backend/.env` set `DATABASE_URL` (your `efm_fir_app` password), `JWT_SECRET`, `FIELD_ENCRYPTION_KEY`, and `HMAC_LOOKUP_KEY`. The exact lookup variable is **`HMAC_LOOKUP_KEY`**. Both sensitive-data keys must contain at least 32 UTF-8 bytes; use separate random values. The application uses the HMAC key to compute SHA-256 HMAC digests for exact-match victim/entity/indicator lookup and duplicate checks. Generate and write keys without printing them:

```powershell
$envPath = (Resolve-Path .env).Path
$lines = [System.Collections.Generic.List[string]]::new([string[]](Get-Content -Path $envPath))
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
$encryptionBytes = New-Object byte[] 48
$hmacBytes = New-Object byte[] 48
$rng.GetBytes($encryptionBytes)
$rng.GetBytes($hmacBytes)
$keyValues = @{
  FIELD_ENCRYPTION_KEY = [Convert]::ToBase64String($encryptionBytes)
  HMAC_LOOKUP_KEY = [Convert]::ToBase64String($hmacBytes)
}
foreach ($name in $keyValues.Keys) {
  $index = -1
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i].StartsWith("$name=")) { $index = $i; break }
  }
  if ($index -ge 0) {
    $currentValue = $lines[$index].Substring($name.Length + 1)
    if ($currentValue -ne "CHANGE_ME" -and -not $currentValue.StartsWith("REPLACE_WITH_")) {
      throw "$name already has a configured value. No key was changed; restore/verify it using approved secret management."
    }
    $lines[$index] = "$name=$($keyValues[$name])"
  } else {
    $lines.Add("$name=$($keyValues[$name])")
  }
}
[System.IO.File]::WriteAllLines($envPath, $lines, [System.Text.UTF8Encoding]::new($false))
[Array]::Clear($encryptionBytes, 0, $encryptionBytes.Length)
[Array]::Clear($hmacBytes, 0, $hmacBytes.Length)
$rng.Dispose()
Remove-Variable keyValues, lines, envPath, index, encryptionBytes, hmacBytes, rng
```

Run from `backend/` after copying `.env.example` to `.env`. This replaces only the documented `CHANGE_ME` or `REPLACE_WITH_...` placeholders and refuses to overwrite any other existing value. Protect `backend/.env` with Windows file-system permissions limited to the application operator and service account. `.env` is Git-ignored. Never paste keys into chat, tickets, command history, logs, or frontend configuration. Environment variables supplied by the service manager take precedence over the file. Restart Uvicorn after changing configuration; the backend loads `backend/.env` relative to its source path, independent of the launch directory.

Victim, entity, and indicator operations require both working encryption and HMAC lookup keys. Startup stops with a message naming any missing, short, or documented placeholder environment variable but never its value. If a key becomes unavailable during operation, sensitive operations still fail closed; no plaintext fallback is used.

To verify configuration without showing secrets, run this from `backend/`:

```powershell
python -c "from app.core.config import get_settings, validate_sensitive_data_keys; validate_sensitive_data_keys(); s=get_settings(); print('Sensitive-data key configuration is valid' if len(s.hmac_lookup_key.encode('utf-8')) >= 32 and len(s.field_encryption_key.encode('utf-8')) >= 32 else 'Sensitive-data key configuration is invalid')"
```

For existing installations, do not generate replacement keys to silence a validation error. Restore the original `HMAC_LOOKUP_KEY` from the approved secret backup. A different HMAC key will produce different lookup digests, so existing indexed victim records will no longer be found by exact identifier search or duplicate checks, although their database rows are not changed. Losing `FIELD_ENCRYPTION_KEY` prevents decrypting existing encrypted values. Key rotation/recovery requires an approved, tested procedure and backup.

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
