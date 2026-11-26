# Known Limitations

- All EFM records and monitoring reports are synthetic and source-defined. There is no live EFM database retrieval, Clari5 adapter, institutional knowledge ingestion, or actual authorized-record intelligence retrieval.
- Natural-language support is a deterministic keyword/intent mapping, not a general language understanding system.
- Ollama integration is optional code only. No model/runtime was installed or tested; no latency, factuality, citation faithfulness, license approval or prompt-injection evaluation is claimed.
- Coordination uses process-local memory, resets on restart, does not support multi-worker consistency, has no assigned employee identity, and is not production workflow persistence.
- Existing role permissions are reused for demonstration only. There is no department scope/assignment authorization and no new roles or permission grants.
- Escalation is a draft-only user action. No reminders, email, messaging, automatic assignment, or external communications occur.
- Report generation includes deterministic synthetic summaries and Excel export; PDF relies on browser print. It is not a bank-approved official report template engine.
- UI runtime validation with an authenticated synthetic account, full responsive browser walkthrough, database integration, full backend suite, and local-model runtime have not been verified.
