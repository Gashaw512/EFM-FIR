# Local Demo Troubleshooting

## `setup-demo.ps1` says Python or Node is missing

Install the supported Python version and Node.js LTS, reopen PowerShell, then rerun setup. Script does not hide failed installs. If dependency setup fails, inspect the package manager output and network/proxy configuration; no AI model is downloaded by this step.

## Database guard refuses connection

The demo accepts only PostgreSQL using a loopback host and database name exactly `efm_fir_demo`. Confirm the server is local, the database exists, and the prompted role can connect. On first setup the database must have no public tables; setup never empties an existing database. Do not change the guard to accept UAT or production.

## Demo user seeding reports rows in `permissions`

Revisions 0004, 0005, and 0008 add permission-catalog and role-permission configuration. The demo seeder now tolerates only rows in `roles`, `permissions`, and `role_permissions`; any populated user, audit, reference, incident, victim, entity, or other application table still blocks initial account creation. The seeder adds missing approved RBAC entries without deleting or rewriting existing ones. After updating to this fix, rerun `setup-demo.ps1` only after its strict guard confirms `.env.demo` targets loopback PostgreSQL `efm_fir_demo`. If any other application table contains rows, stop and investigate; do not clear tables.

## Alembic fails

Read the migration output. Confirm this is a newly created, empty local demo DB. Do not drop tables or edit old migrations to force setup through. Preserve the error and request review. No other application records should be used as a test target.

## Demo login is rejected

Confirm `setup-demo.ps1` completed user creation, use exact local-demo credentials from the setup guide, and verify that `start-demo.ps1` loaded `.env.demo`. Do not create a bypass or edit existing production users. The seed command refuses an unexpected/partial demo user state rather than resetting passwords or role links.

## Ollama or model unavailable

Run `.\check-demo.ps1`. Ensure Ollama is installed and serving on loopback port 11434, then run the explicit `ollama pull qwen3.5:0.8b` command only after approval. Verify `ollama list`. If Ollama listens on a LAN/wildcard address, correct that binding before enabling AI; do not expose port 11434 to the LAN. `start-demo.ps1` no longer fails application startup when Ollama/model/memory checks fail.

The System Administrator can request enable/disable in EFM Intelligence. The backend rejects enablement unless memory is known and at least 2 GiB is available, and loopback Ollama and the configured model are ready. Rejection leaves server state unchanged. Supported questions use clearly labelled deterministic fallback when AI is unavailable. Low memory continues to block inference even if AI was previously requested.

## Port already in use or process startup failed

Stop only EFM demo processes recorded by `.\stop-demo.ps1`. Port 8000 may be reused only when the listener is bound exclusively to loopback, runs the repository backend virtualenv Uvicorn command, reports EFM-FIR API identity, passes liveness/readiness, and has the synthetic-demo boundary active. A reused backend is recorded as unmanaged and left running by shutdown. Port 5173 must be free; other frontends are not reused. If a port is held by another or unverified process, identify it before changing anything. Inspect `.demo-state\backend.err.log` and `frontend.err.log`; secrets are not printed. Partial-startup cleanup stops only processes started by that run.

## API returns 403 in demo mode

The API still applies the existing user's permissions. Use the provided local supervisor for create/edit/report functions and the local manager for review/report. The supervisor must not review or close their own request. Do not edit role grants to ease the demo.

## Live API model check

After setup and with Ollama enabled, run `..\..\verify-ai-demo.ps1` from this directory, or `verify-ai-demo.ps1` from the repository root. The wrapper requires the ignored `.env.demo` created by setup. It runs one synthetic query through the FastAPI route using a test authentication context and audit sink; it does not connect to PostgreSQL or validate a real JWT login. The check fails if model inference, Python figures, reporting periods, citations, or the AI explanation do not meet the assertions.

## Browser sign-in does not start

The demo starter requires ports 8000 and 5173 to be free and binds its own services to `127.0.0.1`. Do not stop an existing listener unless you recognize it as your own demo process. `setup-demo.ps1` creates local synthetic accounts only after the strict demo database guard and data-safety check pass; see the setup guide for usernames and local-only passwords. Use `check-demo.ps1` after both services are running.

## MVP1 stabilization correction (supersedes older startup guidance above)

`start-demo.ps1` starts EFM-FIR even when AI is requested but unavailable. It reports low/unknown memory, missing provider/model, or non-loopback binding and leaves the backend to enforce the same inference guard. Insufficient or unverifiable available memory blocks AI inference at the unchanged 2 GiB threshold; it does not stop EFM-FIR or supported deterministic fallback.

An administrator with the existing `system.health.manage` permission can request AI enable/disable from the Intelligence page. The backend rechecks memory and local Ollama/model availability before accepting enablement, audits accepted changes, and stores requested state in the local user state directory shared across workers. Reloading the page reads server state. A failed preflight is shown to the user and does not change the requested setting.

Demo scripts restore the caller's PowerShell environment when they finish. For normal local startup using the previous `backend/.env` profile, stop only demo-owned processes, close a shell left by an older script version, open a fresh PowerShell window, and follow the normal startup commands in [Local Setup and Run Guide](LOCAL_SETUP_AND_RUN_GUIDE.md). Normal local database `efm_fir_ap` and synthetic demo database `efm_fir_demo` are separate. Never run demo setup, migration, or seeding against `efm_fir_ap`.
