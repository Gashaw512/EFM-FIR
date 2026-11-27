# Local Demo Troubleshooting

## `setup-demo.ps1` says Python or Node is missing

Install the supported Python version and Node.js LTS, reopen PowerShell, then rerun setup. Script does not hide failed installs. If dependency setup fails, inspect the package manager output and network/proxy configuration; no AI model is downloaded by this step.

## Database guard refuses connection

The demo accepts only PostgreSQL using a loopback host and database name exactly `efm_fir_demo`. Confirm the server is local, the database exists, and the prompted role can connect. On first setup the database must have no public tables; setup never empties an existing database. Do not change the guard to accept UAT or production.

## Alembic fails

Read the migration output. Confirm this is a newly created, empty local demo DB. Do not drop tables or edit old migrations to force setup through. Preserve the error and request review. No other application records should be used as a test target.

## Demo login is rejected

Confirm `setup-demo.ps1` completed user creation, use exact local-demo credentials from the setup guide, and verify that `start-demo.ps1` loaded `.env.demo`. Do not create a bypass or edit existing production users. The seed command refuses an unexpected/partial demo user state rather than resetting passwords or role links.

## Ollama or model unavailable

Run `.\check-demo.ps1`. Ensure Ollama is installed and serving on loopback port 11434, then run the explicit `ollama pull qwen3.5:0.8b` command only after approval. Verify `ollama list`. If Ollama listens on a LAN/wildcard address, stop and correct that binding before using it; the preflight fails AI startup when loopback-only cannot be verified. Do not expose port 11434 to the LAN.

`AI_ENABLED=false` means actual model use is off; deterministic results remain available and are labeled. `AI_ENABLED=true` with missing Ollama/model is a startup error, not a silent AI fallback. For a deliberate fallback, edit local ignored `.env.demo` to `AI_ENABLED=false` and restart.

## Port already in use or process startup failed

Stop only the EFM demo processes with `.\stop-demo.ps1`. If a port is held by another application, identify it before stopping it. Inspect `.demo-state\backend.err.log` and `frontend.err.log`; scripts do not print secret configuration. A partial startup stops the other demo process.

## API returns 403 in demo mode

The API still applies the existing user's permissions. Use the provided local supervisor for create/edit/report functions and the local manager for review/report. The supervisor must not review or close their own request. Do not edit role grants to ease the demo.

## Live API model check

After setup and with Ollama enabled, run `..\..\verify-ai-demo.ps1` from this directory, or `verify-ai-demo.ps1` from the repository root. The wrapper requires the ignored `.env.demo` created by setup. It runs one synthetic query through the FastAPI route using a test authentication context and audit sink; it does not connect to PostgreSQL or validate a real JWT login. The check fails if model inference, Python figures, reporting periods, citations, or the AI explanation do not meet the assertions.
