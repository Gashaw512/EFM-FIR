# EFM Intelligence Local Demo Setup (Windows)

**Synthetic local demonstration only.** Never use a development/UAT/production database, real records, Clari5 credentials, or bank user credentials. The demo guard accepts only PostgreSQL `efm_fir_demo` on loopback; demo mode also rejects non-loopback HTTP clients.

## Requirements

- Windows 10 or later, PowerShell 5.1+.
- Repository-supported Python and Node.js LTS.
- PostgreSQL server installed locally and a newly created empty database named `efm_fir_demo`.
- For `qwen3.5:0.8b`, allow at least 6 GB total RAM and 2 GB currently free as a practical preflight floor; this machine reports 7.69 GB total RAM. Windows CIM could not read hardware inventory, but live Ollama inference was verified. The model package reported by Ollama is about 1.32 GB.
- Ollama is optional for app startup, but required for actual AI responses. In this verification, the loopback API and `qwen3.5:0.8b` were available and an actual FastAPI inference test passed.

## One-time setup

Create a **new empty local database** through local pgAdmin or a local PostgreSQL administrator:

```sql
CREATE DATABASE efm_fir_demo;
```

Do not point this command or any subsequent steps at another database. From the repository root:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup-demo.ps1
```

The setup script installs only the repository's declared Python and locked JavaScript dependencies when needed, asks for the local demo DB URL with hidden input, requires explicit demo mode, verifies loopback PostgreSQL database `efm_fir_demo`, and refuses any populated non-RBAC application table on first setup. Migration-created roles, permissions, and role-permission links are treated as configuration, not business records. It generates local-only JWT/encryption/HMAC keys into ignored `.env.demo`, runs the existing migrations against the demo database, then adds only missing approved RBAC rows and creates the two synthetic accounts. Existing roles, permission entries, grants, and any preexisting application data are never deleted or rewritten. It does not install Ollama or download models.

If the isolated database does not exist, create it locally first. If PostgreSQL is not installed or will not start, the script reports that prerequisite; it does not install or alter PostgreSQL services.

## Optional explicit local AI setup

Install Ollama using the [official Windows download instructions](https://ollama.com/download/windows). Start Ollama and verify that port 11434 listens only on `127.0.0.1`/`::1`. Then, as a separate, explicit model-download action:

```powershell
ollama pull qwen3.5:0.8b
ollama list
```

The Ollama catalog lists `qwen3.5:0.8b` at approximately 1.2 to 1.3 GB. The official Qwen 3.5 0.8B model card identifies Apache-2.0 licensing. Review the exact installed artifact/license and Bank software approval before use; this is not a Bank license approval. [Ollama Qwen3.5 catalog](https://ollama.com/library/qwen3.5), [Qwen/Qwen3.5-0.8B model card](https://huggingface.co/Qwen/Qwen3.5-0.8B), [Ollama Windows download](https://ollama.com/download/windows).

Then enable it explicitly:

```powershell
.\setup-demo.ps1 -EnableAI
```

This does not download the model; it verifies the configured model/API/loopback listener before setting AI enabled. The default is `qwen3.5:0.8b`; `-Model <installed-tag>` allows a deliberate local model selection. Setup fails clearly if model/API/binding checks fail. The model receives the natural-language question only in synthetic demo mode and returns a constrained JSON plan. Pydantic schema and semantic checks reject malformed or unrelated plans; supported date/filter fallbacks are deterministic. Python computes all counts, date ranges, currency totals and references. The model explanation receives only qualitative findings; figures and source IDs remain in the authoritative Python result. Generated explanations containing numeric values or record references are rejected. No SQL is accepted or executed.

If Ollama/model is unavailable, leave `AI_ENABLED=false`; the UI says deterministic fallback and does not label it AI. To switch back off, edit only the ignored local `.env.demo` and restart.

## Start, preflight and stop

```powershell
.\start-demo.ps1
.\check-demo.ps1
.\stop-demo.ps1
```

`start-demo.ps1` binds Vite and any backend it starts to loopback. It reuses an existing backend only after verifying the backend virtualenv executable, Uvicorn command, EFM-FIR API identity, liveness/readiness, loopback listener, and active synthetic-demo boundary. The reused backend is recorded as unmanaged and left running by `stop-demo.ps1`. An unrelated or non-demo listener is refused; the frontend port must be free. If startup fails, inspect ignored `.demo-state` logs; secrets are not printed. `check-demo.ps1` checks the guarded local DB, backend health, anonymous API denial, frontend, Ollama model and listener. Run `verify-ai-demo.ps1` for one actual model-backed FastAPI question without making a database connection. Do not use a tunnel or LAN bind in demo mode.

## Synthetic credentials

These fixed credentials are seeded only in the guarded empty `efm_fir_demo` database and have no function against any other EFM-FIR database:

| Username | Password | Existing role | Use |
|---|---|---|---|
| `demo.supervisor` | `LocalDemoSupervisor2026!` | EFM Supervisor | Assistant, analytics, reports, request creation/respond/review actions allowed by existing local role grants; self-review guard still applies |
| `demo.manager` | `LocalDemoManager2026!` | EFM Manager | Read/oversight, report and checker demonstration under existing local role grants |

Use `demo.supervisor` to create/respond to a request, then sign in as `demo.manager` to review/clarify/close it. This uses existing roles only and does not grant a production permission. Never reuse these credentials, expose the local service, or apply the demo users to a non-demo database.

## Reset and removal

`stop-demo.ps1` stops only the process IDs/executables recorded by this repository's start script and preserves the database. To start a fresh demo, use a separately created empty disposable database and a separate `.env.demo`; do not drop or recreate the current DB casually. No database-reset command is supplied. Remove `.env.demo` and `.demo-state` only after stopping the demo and preserving any needed synthetic demonstration results. The database itself must be removed only by an administrator who has verified its exact local disposable target.
