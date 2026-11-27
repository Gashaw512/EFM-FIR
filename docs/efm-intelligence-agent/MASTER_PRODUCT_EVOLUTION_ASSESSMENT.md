# EFM Intelligence master product evolution: Phase 0 assessment

**Assessment basis:** checked-out branch `feature/efm-intelligence-platform-foundation`, commit `ca42173949742ff075504930967b015c88b98fc3`, repository instructions, current Phase 1/2/3 status documents, backend routes/services/permissions, frontend workspace, configuration, models and migration history. No database was connected.

## Verified current capability

- EFM-FIR is a React/FastAPI modular monolith with PostgreSQL/SQLAlchemy/Alembic, existing JWT authentication and five existing roles.
- The Intelligence route is protected by existing incident-view or oversight permissions. The current synthetic endpoints are deployment-gated; they do not activate real EFM data.
- The assistant uses fixed synthetic confirmed-incident and process-local coordination fixtures. The current analytical operations are count, category, region, recorded method, financial loss by currency, period comparison, monthly trend and synthetic coordination summary.
- Optional Ollama is accessed server-side. It proposes bounded typed operations; Python computes the results. No model/database direct connection, live EFM retrieval, approved knowledge corpus, document ingestion, model evaluation registry, fine-tuning runtime, or durable department/employee coordination was found.
- Coordination demonstration requests require a synthetic incident reference, are held in process memory, and reset on restart. It does not support an operational department inbox, authenticated employee assignment, or durable response history.
- Current permissions have no dedicated knowledge approval, AI configuration/model governance, training approval, or department/object-scope permissions. Repository guidance requires preserving the five roles and prohibits Clari5 integration.

## Scope conflict and approval boundary

The master product direction expands the repository's current standalone incident-registry scope into an enterprise intelligence and coordination platform. The repository instructions explicitly preserve the current product boundary and role set. Therefore, the requested broader product direction is treated as proposed scope, not as an approved bank decision. No role was added, no permission was granted, no production source was activated, and Clari5 remains excluded.

Knowledge collection, document classification, employee/department membership, SLA calendars, escalation authority, conversation retention, training-data eligibility, model approval/rollback and new administration permissions require named business, data-owner, IAM and Information Security decisions before operational implementation.

## Phase 1 work completed in this increment

- Added authoritative synthetic metric definitions, source/method statements, limitations, filter dimensions, business terms and suggested questions to the capability/semantic registry.
- Passed only the caller-permitted business semantics to the local model's planning context.
- Derived suggested questions from the same permission-filtered capabilities. Removed the duplicate global suggestion list from demo configuration.
- Preserved bounded multi-operation Python execution and the four existing working workspace areas. No placeholder Knowledge Centre, Investigations, Admin or model-management routes were added.
- Extended the catalogue into separate metric, dimension, terminology and capability definitions, with permissions, profile availability, evidence requirements, period/currency semantics and explicit unavailable measures.
- Replaced the active contextual planner's broad question-kind/intent keyword ladder with a structured proposal validated against semantic definitions. Each operation needs verbatim supporting text from the current user request or validated prior turn; operations, metrics, filters, dates, permissions and shared scope are checked before execution.
- Added 23 synthetic model-planning evaluation cases and a loopback-only Ollama harness. It detected the existing `qwen3.5:0.8b`, but inference did not run because 0.62 GiB available RAM was below the 2 GiB preflight minimum. Actual model quality remains unverified.
- Configured business-date handling through an IANA timezone setting (development default `Africa/Addis_Ababa`); bank confirmation is still required.
- Corrected named current/previous-quarter fallback wording and response facts after a regression test found generic first/second period labels.
- The focused unit/API suite now passes **71 tests**; this remains synthetic/mock test coverage, not live model or browser evidence.

This is still a synthetic semantic catalogue, not an approved enterprise data dictionary or a live query engine.

## Sequenced implementation plan and risk gates

| Phase | Deliverable | Current status | Gate / principal risk |
|---|---|---|---|
| 0. Assessment | Source-aligned capability baseline, scope conflict and risks | Completed | Product-owner acceptance of proposed expanded scope |
| 1. Intelligence workspace and semantics | Natural-language planning, authoritative metric/dimension definitions, evidence-backed output | Partially implemented and synthetic tests passing; actual installed-model evaluation blocked by RAM preflight | EFM approval of metric definitions; model quality and real source retrieval remain unverified/disabled |
| 2. Durable coordination | General request domain, department/user membership, transitions, audit, due dates and inboxes | Not implemented | Workflow/SLA/ownership/segregation decisions and verified disposable PostgreSQL before migrations |
| 3. Knowledge Centre | Secure upload, classification, approval, extraction, ACL-filtered retrieval and citations | Not implemented | Data-owner approval, classification/retention, malware/OCR infrastructure and document authorization model |
| 4. Governed AI learning | Feedback review, evaluation data, model/prompt registry; training only if runtime exists | Not implemented | Approved datasets, evaluation gates, model-license/artifact review and authorized operators |
| 5. Administration/governance | Versioned, audited, least-privilege settings and approval workflows | Not implemented | Separate permissions and approver/rollback ownership; no reuse of blanket admin rights |
| 6. UAT/operational readiness | End-to-end security, resilience, migration, monitoring, backup and recovery evidence | Not started | Formal business, IT, Information Security and change approvals |

## Risk assessment

1. **Scope and governance:** implementing the proposed organization-wide platform without approving business ownership could change the product's purpose and create unapproved role access.
2. **Confidential retrieval:** model context can disclose restricted content unless authorization is applied before retrieval and rechecked before response; no document retrieval exists today.
3. **Data quality and semantics:** current metrics describe illustrative fixtures only. They must not be presented as production definitions until EFM and data owners approve them.
4. **Coordination persistence:** process-local state can be lost and is not department-isolated; it is unsuitable for operational requests.
5. **Document ingestion:** parsing, OCR, malware scanning, retention and access revocation require approved infrastructure and operational ownership.
6. **Training claims:** no training runtime is present. Prompts, RAG, feedback or model registration are not weight training.
7. **Database verification:** this environment has not established a safe disposable PostgreSQL target. No schema or migration work should begin until one is independently verified.

## Immediate technical boundary

Proceed with synthetic, non-schema Phase 1 work and tests. Keep production data, UAT data, Clari5, document ingestion, new permissions, persistent conversations and migration-backed coordination disabled. Stop at Phase 2 design until business decisions and disposable database verification are available.
