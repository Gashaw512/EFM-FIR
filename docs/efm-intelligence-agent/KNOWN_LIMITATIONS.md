# Known Limitations

- All EFM records and monitoring reports are synthetic and source-defined. There is no live EFM database retrieval, Clari5 adapter, institutional knowledge ingestion, or actual authorized-record intelligence retrieval.
- Natural-language analytics planning can use the optional local Ollama model, but its plan is restricted to an allow-listed schema and exact results still come from deterministic Python over the synthetic fixture. Small models may misinterpret questions; unsupported requests should be clarified rather than treated as incident queries.
- Conversation context is held in process memory, scoped to the authenticated user, limited to recent turns, and expires after 30 minutes of inactivity. It is lost when the backend restarts, is not shared across workers, and is not restored after a browser reload. It is not incident evidence.
- The current assistant is not a general EFM knowledge base: it has a fixed product description and synthetic analytics only. Institutional document RAG, evaluation feedback workflows, model profiles, fine-tuning and live database retrieval are not implemented.
- The configured Qwen 3.5 0.8B model is resource-constrained and has shown query-plan interpretation errors. Do not assume follow-up understanding or Amharic quality without actual model testing on suitable hardware.
- Ollama is optional and loopback-only. Recent model-backed inference has been verified with synthetic fixtures, but the latest conversational-context path has only been unit-tested with a mocked model; no live latency, follow-up factuality, citation faithfulness, Amharic, license approval or prompt-injection evaluation is claimed.
- Coordination uses process-local memory, resets on restart, does not support multi-worker consistency, has no assigned employee identity, and is not production workflow persistence.
- Existing role permissions are reused for demonstration only. There is no department scope/assignment authorization and no new roles or permission grants.
- Escalation is a draft-only user action. No reminders, email, messaging, automatic assignment, or external communications occur.
- Report generation includes deterministic synthetic summaries and Excel export; PDF relies on browser print. It is not a bank-approved official report template engine.
- UI runtime validation with an authenticated synthetic account, full responsive browser walkthrough, database integration, full backend suite, and local-model runtime have not been verified.
