# Customization Guide

## Synthetic fixture

Edit `backend/app/services/intelligence_demo.py` and tests to change fictional records. Keep money as `Decimal`, preserve original currencies and fictional source references, and use only synthetic values.

## Central demonstration configuration

`backend/app/config/intelligence_demo.json` holds suggested analytical questions, departments, allowed display statuses, report labels, dataset name and assistant system instructions. The backend shape-checks it in `intelligence_demo_config.py`; the protected AI status/configuration response supplies questions and report labels to React. The backend remains the authority for allowed model filters and lifecycle transitions.

## Analytics and AI

- Deterministic calculations and bounded query-plan execution: `backend/app/services/intelligence_workspace.py`.
- Ollama endpoint, status, natural-language query plan and summary: `backend/app/services/local_ai.py`.
- Runtime settings and exact demo DB safety guard: `backend/app/core/config.py`.
- Local ignored settings and account creation are managed by root `setup-demo.ps1`, `.env.demo`, and `backend/scripts/seed_intelligence_demo.py`.

Only enable AI in isolated synthetic demo mode. Do not remove the loopback client restriction, exact local database-name guard, local-client middleware, query-plan allow-list, Python calculation path, or fallback labeling. No model artifact is bundled/downloaded by setup. Do not add real data, direct DB access, SQL output, external AI APIs, or tools to the model.

## Coordination and reports

Process-local lifecycle state is in `backend/app/services/coordination_demo.py`. It resets on restart and is not production workflow storage. Report types are listed centrally in JSON, validated server-side in `backend/app/api/intelligence_demo.py`, and rendered by `frontend/src/pages/EfmIntelligence.tsx`. Preserve clear status/source separation and exact server-formatted currency strings.

## Change process

Confirm business requirements; add synthetic tests for query schema, calculations, citations, permissions, and fallback; run Python checks and frontend build; use only a verified disposable DB for destructive fixtures; update actual implementation and limitation reports. Any durable coordination, new permission, production data source or reference-data lifecycle requires approvals and separate design.
