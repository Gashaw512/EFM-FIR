# Execution Guide — EFM Intelligence Agent

**Current status:** Documentation-only assessment. The AI service, model runtime, endpoints, index and frontend assistant do not exist in the inspected codebase.

## 1. Existing EFM-FIR application

Use the current repository instructions and environment-specific guides:
- `WINDOWS_SETUP.md`
- `DATABASE_SETUP.md`
- `LINUX_DEPLOYMENT_GUIDE.md`
- `EFM-FIR_UBUNTU_24.04_UAT_DEPLOYMENT_MANUAL_wb-froud-vm1.md`

Do not assume commands from one environment apply to another. Confirm the checked-out commit and actual configuration before running commands. Never expose secrets or use production records in development.

## 2. AI service startup

There is no verified AI startup command or service name yet. Do not run guessed commands such as an assumed Ollama model pull, systemd unit or Python module. Once the runtime and packaging are approved, add exact commands and expected output here.

## 3. Model health verification

No model endpoint or health route is configured. Future execution guide must specify:
- private model health endpoint;
- model identifier and exact version/hash;
- expected readiness response;
- inference smoke test using synthetic prompt;
- timeout and resource threshold;
- failure behavior and disable procedure.

## 4. API connectivity

No AI API route is registered in `backend/app/main.py`. After implementation, document a health/diagnostic endpoint that does not disclose model secrets, host internals or sensitive data. Test from the application service identity, not a public browser.

## 5. Database connectivity

The existing EFM-FIR application uses PostgreSQL via SQLAlchemy and has existing health routes `/api/health` and `/api/health/db`. The AI-specific read-only role/views do not exist. Do not create credentials or grant database access until the DBA approves the exact objects and scope.

## 6. Document retrieval

No document ingestion pipeline, vector index, embedding model or RAG endpoint exists. Before this section can contain execution commands, the document owner, supported file types, parser sandbox, malware scanning, ACL metadata, versioning, index store and deletion process must be selected and tested.

## 7. Tests

No AI test module or test command exists. Future tests must use synthetic data, isolated test services and a test PostgreSQL database that is confirmed safe. The existing backend test fixture can drop/recreate the configured test database public schema; never run it against development, UAT or production data.

## 8. Logs and service operations

No AI systemd unit or log source exists. Once deployed, record exact approved commands for status, journal/log review, restart and stop. Restrict log access and avoid raw prompts, customer identifiers, tokens and secrets.

## 9. Existing system troubleshooting principles

- Authentication failure: inspect safe auth event metadata; never print tokens/passwords.
- Permission denied: verify backend permission mapping; do not bypass route dependencies.
- Database failure: use existing health check and approved DBA diagnostics.
- Sensitive-data protection failure: do not disable encryption/HMAC validation to restore service.
- Model failure (future): disable AI capability; continue EFM-FIR manual workflow.
- Retrieval failure (future): abstain rather than answer from model memory.
- Invalid citation (future): reject response and investigate source/index freshness.

## 10. Completion requirement

This guide must be updated with exact commands only after an AI implementation is merged and deployed to an approved non-production environment. Each command must be tested on that environment and include expected output, permissions, rollback and secret-handling notes.
