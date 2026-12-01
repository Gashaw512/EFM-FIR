# AI Configuration Guide

The prototype's optional local Ollama integration has two calls: (1) it sends the natural-language question to a local model, which must return a strict JSON analytical plan; (2) Python validates the plan and performs deterministic fixture-only calculations, then sends the question plus qualitative synthetic findings for a separately labeled explanation. The model has no DB credentials, tools, SQL access or ability to write records. Use only the synthetic local demo.

## Configuration

The Windows setup script writes AI disabled by default into ignored `.env.demo`. Only after manually installing Ollama, explicitly downloading the approved demo model, checking its loopback listener and reviewing license do you enable AI:

```dotenv
AI_ENABLED=true
AI_PROVIDER=ollama
AI_MODEL=qwen3.5:0.8b
AI_BASE_URL=http://127.0.0.1:11434
AI_TIMEOUT=45
AI_MAX_OUTPUT_TOKENS=500
```

The backend permits this path only when `EFM_DEMO_MODE=true`, the database guard confirms local PostgreSQL `efm_fir_demo`, and the Ollama URL is HTTP loopback. The model name must appear in the local `/api/tags` result. It does not follow redirects. The model endpoint is never sent to the browser. Keep Ollama bound to `127.0.0.1`; do not expose its unauthenticated local API to another host. If the model is unavailable, the assistant remains deterministic and names the fallback reason. If enabled AI fails at startup preflight, startup stops rather than silently pretending AI is available.

The natural-language question is explicitly sent to the local model only in this isolated synthetic demo. It is enclosed as untrusted input; output must conform to a Pydantic allow-list with date/filter validation. Python remains authoritative for figures and references. The second local-model response is clearly separated from verified calculations. No model, weights or runtime are bundled or automatically downloaded. Review model license, artifact checksum/provenance, hardware, resource use, and approval before any installation. See [actual test results](ACTUAL_AI_TEST_RESULTS.md) for the live synthetic API inference outcome and its limitations.

## Conversation context

Within a browser session, the assistant sends the current user-scoped conversation ID with each question. Recent prior question/verified-answer pairs may be sent to local Ollama to resolve an explicit follow-up such as “What about Digital Banking?”. Conversation state is held in backend process memory only, expires after 30 minutes of inactivity, is bounded to recent turns, and is cleared with **New conversation**. It is not written to the database or audit log and is not shared across workers. Restarting the backend or refreshing the browser ends the context. The model receives context as untrusted text, never as evidence; Python still validates and calculates the current result. If AI is unavailable, the assistant asks the user to restate a follow-up as a complete question.

## Model evaluation status

Actual local inference with `qwen3.5:0.8b` was verified through the FastAPI router using synthetic fixtures. This does not verify the React browser journey, JWT login, database-backed setup, general model factuality, Amharic, Bank licensing approval, or production use. The live model initially returned a schema-valid but semantically incorrect plan; semantic validation rejected it and Python handled the explicit date comparison. See [Actual AI Test Results](ACTUAL_AI_TEST_RESULTS.md).

## Operational AI configuration (2026-12-01)

Employees use the Assistant at **EFM Intelligence**. System Administrators use the separate **AI Intelligence Administration** page (`/ai-governance`), protected by the existing `system.health.manage` permission. Notifications remains an independent administration page.

The operational model provider currently supported is local Ollama only. Administrators may configure an installed model name and an HTTP loopback service address. External addresses, URL credentials, arbitrary paths, and alternate providers are rejected. This integration uses no credentials. Settings are stored in the existing `SystemSetting`; no migration is needed. Bank IT must provision Ollama and an approved model on the application host, bind it to loopback, and confirm model licensing and resource suitability. EFM-FIR does not install or download models.

A real model availability check is required before enablement. The backend verifies the exact configured model appears in Ollama's model list and enforces the existing 2 GiB available-memory threshold before enablement and inference. The employee query remains deterministic: backend services apply permissions and calculate the result. When enabled and available, Ollama receives only the validated aggregate answer, aggregate facts, reporting period and calculation description. It receives no question text, SQL, database session, credentials, record-level rows, evidence or customer identifiers. Numeric model output is rejected; deterministic figures remain authoritative. When the model is disabled, unavailable or blocked, the deterministic answer remains available with an honest status. Operational failures never trigger synthetic fallback.

The optional fictional demonstration model has a separate control and status under AI Model administration. It never supplies operational answers. Operational Data controls reuse existing source settings and backend capability enforcement; user permissions always apply independently. Knowledge document approval, indexing and retrieval are not implemented; incident evidence is not included. Model training is **Not configured**. No production database or model health test was performed as part of this change. Verify deployment status through the authorized operator process.