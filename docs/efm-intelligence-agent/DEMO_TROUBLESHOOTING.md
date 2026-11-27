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

Run `.\check-demo.ps1`. Ensure Ollama is installed and serving on loopback port 11434, then run the explicit `ollama pull qwen3.5:0.8b` command only after approval. Verify `ollama list`. If Ollama listens on a LAN/wildcard address, stop and correct that binding before using it; the preflight fails AI startup when loopback-only cannot be verified. Do not expose port 11434 to the LAN.

`AI_ENABLED=false` means actual model use is off; deterministic results remain available and are labeled. `AI_ENABLED=true` with missing Ollama/model is a startup error, not a silent AI fallback. For a deliberate fallback, edit local ignored `.env.demo` to `AI_ENABLED=false` and restart.

## Port already in use or process startup failed

Stop only EFM demo processes recorded by `.\stop-demo.ps1`. Port 8000 may be reused only when the listener is bound exclusively to loopback, runs the repository backend virtualenv Uvicorn command, reports EFM-FIR API identity, passes liveness/readiness, and has the synthetic-demo boundary active. A reused backend is recorded as unmanaged and left running by shutdown. Port 5173 must be free; other frontends are not reused. If a port is held by another or unverified process, identify it before changing anything. Inspect `.demo-state\backend.err.log` and `frontend.err.log`; secrets are not printed. Partial-startup cleanup stops only processes started by that run.

## API returns 403 in demo mode

The API still applies the existing user's permissions. Use the provided local supervisor for create/edit/report functions and the local manager for review/report. The supervisor must not review or close their own request. Do not edit role grants to ease the demo.

## Live API model check

After setup and with Ollama enabled, run `..\..\verify-ai-demo.ps1` from this directory, or `verify-ai-demo.ps1` from the repository root. The wrapper requires the ignored `.env.demo` created by setup. It runs one synthetic query through the FastAPI route using a test authentication context and audit sink; it does not connect to PostgreSQL or validate a real JWT login. The check fails if model inference, Python figures, reporting periods, citations, or the AI explanation do not meet the assertions.

## Browser sign-in does not start

The demo starter requires ports 8000 and 5173 to be free and binds its own services to `127.0.0.1`. Do not stop an existing listener unless you recognize it as your own demo process. `setup-demo.ps1` creates local synthetic accounts only after the strict demo database guard and data-safety check pass; see the setup guide for usernames and local-only passwords. Use `check-demo.ps1` after both services are running.
