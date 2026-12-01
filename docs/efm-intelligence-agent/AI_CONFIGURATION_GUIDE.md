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

## Current EFM Intelligence administration workspace (2026-12-01)

System Administrators open **EFM Intelligence → Administration** using the existing `system.health.manage` permission. The former `/ai-governance` path redirects to this section. Notifications remain on their separate administration page. Operational data-source settings use the same EFM-FIR database session and audited source configuration; the displayed connection state is the last recorded connection test, not a continuous health probe.

`GET /api/intelligence/ai-service-status` is administrator-only. It reports that no model is configured for operational record access and, when the isolated synthetic demo is allowed, exposes only the existing local model's safe health fields. It does not return provider addresses or credentials. Its last-successful-health field is currently unrecorded. Operational model configuration, approved knowledge document registration/review/indexing/retrieval, and model training are not implemented. The page labels those functions accordingly; no incident evidence is made available to Intelligence.
