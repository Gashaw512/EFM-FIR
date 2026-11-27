# AI Configuration Guide

The prototype's optional local Ollama integration has two calls: (1) it sends the natural-language question to a local model, which must return a strict JSON analytical plan; (2) Python validates the plan and performs deterministic fixture-only calculations, then sends the question plus minimized synthetic results/references for a separately labeled explanation. The model has no DB credentials, tools, SQL access or ability to write records. Use only the synthetic local demo.

## Configuration

The Windows setup script writes AI disabled by default into ignored `.env.demo`. Only after manually installing Ollama, explicitly downloading the approved demo model, checking its loopback listener and reviewing license do you enable AI:

```dotenv
AI_ENABLED=true
AI_PROVIDER=ollama
AI_MODEL=qwen3.5:4b
AI_BASE_URL=http://127.0.0.1:11434
AI_TIMEOUT=20
AI_MAX_OUTPUT_TOKENS=400
```

The backend permits this path only when `EFM_DEMO_MODE=true`, the database guard confirms local PostgreSQL `efm_fir_demo`, and the Ollama URL is HTTP loopback. The model name must appear in the local `/api/tags` result. It does not follow redirects. The model endpoint is never sent to the browser. Keep Ollama bound to `127.0.0.1`; do not expose its unauthenticated local API to another host. If the model is unavailable, the assistant remains deterministic and names the fallback reason. If enabled AI fails at startup preflight, startup stops rather than silently pretending AI is available.

The natural-language question is explicitly sent to the local model only in this isolated synthetic demo. It is enclosed as untrusted input; output must conform to a Pydantic allow-list with date/filter validation. Python remains authoritative for figures and references. The second local-model response is clearly separated from verified calculations. No model, weights or runtime are bundled or automatically downloaded. Review model license, artifact checksum/provenance, hardware, resource use, and approval before any installation. See [actual test results](ACTUAL_AI_TEST_RESULTS.md); real inference has not been verified in this environment.

## Model evaluation status

No model was installed or invoked in the implementation environment. The application includes the real optional Ollama client path, but actual inference, suitability, Bank licensing approval, latency, factuality, prompt resistance and production use remain unverified. Follow [Final Demo Setup Guide](FINAL_DEMO_SETUP_GUIDE.md) for an explicit local setup action.
