# AI Configuration Guide

The prototype's optional summarizer supports only a server-side Ollama HTTP API bound to loopback. It receives a minimized synthetic evidence object already calculated by Python. It has no DB credentials, retrieval tools, or arbitrary URL/path configuration. Do not use real banking information in this prototype.

## Configuration

Add settings to the backend environment only when an approved local test model has already been installed:

```dotenv
AI_ENABLED=false
AI_PROVIDER=ollama
AI_MODEL=qwen3.5:4b
AI_BASE_URL=http://127.0.0.1:11434
AI_TIMEOUT=20
AI_MAX_OUTPUT_TOKENS=400
```

Set `AI_ENABLED=true` only for a controlled synthetic evaluation. The backend rejects non-loopback hosts by falling back to deterministic mode. The model endpoint is never sent to the browser. Keep Ollama bound to `127.0.0.1`; do not expose its unauthenticated local API to another host. The status badge reflects whether the local tags endpoint responds. If unavailable, the assistant remains deterministic.

The prompt contains only the deterministic answer, period, aggregate count and synthetic source references. User question text is not sent to the model. The model wording is labeled non-authoritative and never replaces numeric facts or source citations. No model, weights or runtime are bundled or automatically downloaded. Review model license, artifact checksum/provenance, hardware, resource use, and bank approval before any installation.

## Model evaluation status

No model was installed or invoked for this implementation. Ollama/Qwen are optional future evaluation choices documented in [Local AI Setup Guide](LOCAL_AI_SETUP_GUIDE.md) and [AI Evaluation Results](AI_EVALUATION_RESULTS.md); suitability, licensing approval, latency, factuality, prompt resistance and production use remain unverified.
