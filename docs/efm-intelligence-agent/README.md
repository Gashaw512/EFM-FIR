# EFM Intelligence Agent

**Wegagen Bank | Enterprise Fraud Management Division**  
**Tagline:** Intelligent Coordination. Institutional Fraud Intelligence. Better Management Decisions.  
**Status:** Phase D synthetic prototype plus Increment 1 conversational orchestration and Increment 2 initial productization work on `feature/efm-intelligence-platform-foundation`; not merged, deployed, approved, or production-ready
**Assessment date:** 26 November 2026

## Increment 5 stabilization (27 November 2026)

The API now separates planner outcome, answer outcome, execution method, explanation outcome, and whether a model or fallback actually contributed. Ollama inference and the synthetic model-evaluation harness share the unchanged 2 GiB free-memory preflight. The initial preflight confirmed Ollama and the configured model were reachable; available memory measured 0.75 GiB, then 0.69 GiB on the final harness run, so inference was safely blocked. The non-database backend unit suite passed (88); Python compilation and frontend production build passed. Authenticated browser acceptance remains unverified. This is not production-ready and MVP acceptance is blocked by local resource and browser/test-account availability. See [Increment 5 acceptance report](INCREMENT_5_ACCEPTANCE_REPORT.md).

## Current Increment 4 status (27 November 2026)

Increment 4 keeps the assistant as the default synthetic workspace, adds truthful per-response model/fallback metadata to its typed API contract, improves the bounded assistant request/error/retry experience, and labels the fixture-only analytics, coordination and report tools as demonstrations. Contextual links direct users to the authoritative operational Historical Intelligence, Incident Registry and Reports & Analytics modules. The focused backend suite passed **71 tests** and the frontend TypeScript/production build passed. Browser, PostgreSQL and live Ollama evaluation were not performed. See [Increment 4 Implementation Report](INCREMENT_4_IMPLEMENTATION_REPORT.md).

## Current Phase 1 semantic-planning status (27 November 2026)

The synthetic semantic catalogue now separates metrics, dimensions, business terminology and capabilities. The assistant's active local-model planner proposes bounded structured operations with metric IDs and operation-level question evidence; backend validation checks permissions, filters, dates, context and operation scope before deterministic Python calculations. Financial loss, amount involved, amount recovered and outstanding loss remain distinct; unavailable synthetic fields are refused rather than substituted. Relative reporting dates use configurable `BUSINESS_TIMEZONE` (development default `Africa/Addis_Ababa`).

The focused safe backend/API suite passed **71 tests**. Ollama and `qwen3.5:0.8b` were detected locally, but actual model evaluation did not run because only 0.62 GiB RAM was free (2.0 GiB preflight threshold). No live-model performance or accuracy claim is made. The phase remains partial; see [AI Evaluation Results](AI_EVALUATION_RESULTS.md), [Development and Testing](DEVELOPMENT_AND_TESTING.md), and [Known Limitations](KNOWN_LIMITATIONS.md).

## 1. Project overview

**Documentation note:** Sections below include historical assessment text prepared before Phase C/Phase D implementation. The Phase D status section at the end is the current implementation record and supersedes earlier statements that no prototype endpoint or page exists.

EFM Intelligence Agent is a proposed, locally hosted AI-assisted extension to the existing EFM-FIR application. Its purpose is to help authorized EFM personnel retrieve and understand institutional fraud information, prepare incident-related communications, summarize historical records, and produce management intelligence.

It is an assistant, not an autonomous fraud decision-maker. It must not determine guilt, confirm fraud, block transactions, change incident records, assign work, send messages, escalate cases, or close incidents without an authorized human decision and a separately approved workflow.

**EFM-FIR remains the bank's confirmed fraud incident registry and historical information platform. Clari5 remains the bank's fraud monitoring and detection platform.** This proposal does not replace, duplicate, or establish a dependency on Clari5.

## 2. Current EFM-FIR baseline

Repository inspected: [Gashaw512/EFM-FIR](https://github.com/Gashaw512/EFM-FIR), working branch `docs/efm-intelligence-agent-assessment` (the earlier baseline was prepared against `master`). The repository contains a React/TypeScript/Vite frontend and Python/FastAPI backend using SQLAlchemy 2, PostgreSQL, Alembic and Pydantic 2.

The current application provides incident registration and review, historical import, incident search and detail, dashboards, reports, historical intelligence, entity and victim registries, protected indicator search, reference-data administration, user/role management, audit viewing and system health endpoints.

The application has five existing roles: System Administrator, EFM Manager, EFM Supervisor, EFM Officer and Read-Only EFM User. Authorization is enforced by backend permission dependencies; frontend navigation is not a security boundary.

**Important scope finding:** the repository does not currently implement a complete departmental ticketing and coordination workflow. Some preparatory fields/models exist, but there are no complete APIs/UI for department assignments, responder submissions, clarification cycles, due-date management, escalation or departmental performance. The proposed ticketing and communication capabilities therefore depend on an approved coordination-workflow design, not merely an AI interface.

The second-stage validation, three-capability architecture, source permission snapshot, conceptual models, proposed API contract, local model/runtime comparison, threat model, public-repository visibility finding, decisions, and next gates are in [Phase 2 Architecture Validation](PHASE_2_ARCHITECTURE_VALIDATION.md). This is design documentation only; no implementation or approval is implied.

The management review package is organized as follows:

- [Management Decision Paper](MANAGEMENT_DECISION_PAPER.md)
- [Architecture Workshop Agenda](ARCHITECTURE_WORKSHOP_AGENDA.md)
- [Business Requirements](BUSINESS_REQUIREMENTS.md)
- [Role Authorization Approval Matrix](ROLE_AUTHORIZATION_APPROVAL_MATRIX.md)
- [AI Data Classification Matrix](AI_DATA_CLASSIFICATION_MATRIX.md)
- [Pilot Scope and Acceptance Criteria](PILOT_SCOPE_AND_ACCEPTANCE_CRITERIA.md)
- [Management Risk and Decision Register](MANAGEMENT_RISK_AND_DECISION_REGISTER.md)

These documents are proposed for management discussion. No approval is recorded until the responsible bank authorities complete the decision record.

The integrated product, UI direction, navigation proposal, source-adapter design and Clari5 access-method assessment for the proposed synthetic prototype are in [Phase B Design and Integration Proposal](PHASE_B_DESIGN_AND_INTEGRATION_PROPOSAL.md). No Clari5 connection or application UI change is implemented by that proposal.

The root `README.md` is intentionally preserved. This document is the README for the proposed extension.

## 3. Objectives and scope

### In scope
- Natural-language access to authorized incident records.
- Explainable, deterministic registry statistics with record references.
- Similar-incident discovery and historical pattern summaries.
- Drafting and summarizing incident-related communications.
- Ticket/assignment assistance once an approved coordination workflow exists.
- Retrieval over approved internal documents and professional guidance.
- Local model execution and bank-controlled data processing.
- Human review, source citation, access control, audit and AI governance.

### Out of scope
- Transaction monitoring, real-time fraud detection or transaction blocking.
- Replacing Clari5, the core banking system or existing EFM-FIR workflows.
- Autonomous fraud confirmation, guilt assessment or risk adjudication.
- Autonomous write operations, sending messages, reassignment, escalation or closure.
- Public AI APIs or external transmission of confidential bank data.
- Unapproved database schema changes or production deployment.

## 4. Proposed capabilities

1. **Fraud Registry Assistant:** answer count, category, channel and period questions using validated database queries; show filters, definitions, as-of time and incident references.
2. **Ticketing and Follow-up Assistant:** summarize approved assignment/ticket records, identify missing request details, draft reminders and summarize outstanding responses. This requires the coordination module to exist first.
3. **Communication Assistant:** prepare formal drafts from verified incident and assignment context; never invent facts, recipients, deadlines or policy.
4. **Historical Intelligence Assistant:** retrieve comparable recorded incidents and describe observed similarities without claiming causation or guilt.
5. **Management Intelligence Assistant:** report validated counts, ratios and response metrics with explicit denominators, period boundaries and currency treatment.
6. **Fraud Knowledge Assistant:** answer from approved policy/procedure documents with source title, version, page/section and retrieval date.

## 5. Architecture principles

- Preserve the current FastAPI, PostgreSQL, React and TypeScript stack.
- Put the AI feature behind the existing authenticated EFM-FIR API. Do not expose the model runtime directly to browsers or general bank networks.
- Reuse the existing JWT identity and backend permission model; introduce AI-specific permission codes only after role-owner approval.
- Use deterministic SQL/service functions for statistics. Do not let an LLM generate and execute arbitrary SQL.
- Use retrieval-augmented generation (RAG) only for unstructured approved knowledge; filter by document access policy before retrieval and recheck access before returning excerpts.
- Keep model execution on bank-controlled infrastructure. No public AI endpoint.
- Treat user prompts, uploaded files, retrieved records and documents as untrusted data.
- Separate suggestions and drafts from approved business actions.
- Keep audit events free of unnecessary customer data, secrets and full sensitive prompts.
- Maintain a kill switch, timeouts, quotas and graceful degradation when the model is unavailable.

## 6. Technology selection

The current stack is confirmed; AI components are not installed or selected in the repository. Candidate options such as Ollama, Qwen-family open-weight models and PostgreSQL pgvector are evaluation candidates only.

The first release should minimize components: an internal AI orchestration module/service, one approved local inference runtime, deterministic analytics services, and a document retrieval component. Add a vector extension or separate vector store only after an access-control, operations, backup and scale assessment. LangGraph is not a prerequisite; use it only if a measured multi-step workflow requires it.

Model selection must consider license and permitted commercial/internal use, model provenance, security advisories, supported languages, output quality on synthetic bank scenarios, hardware fit, inference latency, context length and lifecycle support.

## 7. Repository map

- `backend/app/main.py`: FastAPI application and router registration.
- `backend/app/api/`: existing API routers and authorization dependencies.
- `backend/app/api/deps.py`: bearer-token authentication context and permission enforcement.
- `backend/app/core/permissions.py`: permission catalog and five-role grant matrix.
- `backend/app/core/security.py`: Argon2id and JWT helpers.
- `backend/app/services/`: existing business logic, audit and sensitive-field protection.
- `backend/app/models/`: PostgreSQL/SQLAlchemy models.
- `backend/migrations/`: Alembic migrations.
- `frontend/src/App.tsx`: routes and protected pages.
- `frontend/src/lib/auth.tsx`: authenticated user and permission context.
- `frontend/src/lib/api.ts`: Axios API client and bearer token attachment.
- `frontend/src/components/navigation.ts`: permission-filtered navigation.
- `docs/efm-intelligence-agent/`: this assessment and design documentation.

## 8. Prerequisites and environment

Existing application prerequisites must be taken from the repository's current `WINDOWS_SETUP.md`, `DATABASE_SETUP.md` and approved deployment manual. The backend dependency file currently specifies FastAPI, Uvicorn, SQLAlchemy, Alembic, psycopg, Pydantic, Argon2, PyJWT, cryptography and existing utility/test packages. The frontend lockfile and `package.json` define the JavaScript toolchain.

AI-specific prerequisites are **not yet verified**:
- Bank-approved AI compute host or isolated VM.
- Supported CPU/GPU, RAM, storage and OS.
- Approved model/runtime version and license.
- Approved model artifact acquisition, integrity verification and offline transfer process.
- Firewall rules, TLS certificates, service identity and secret storage.
- Approved document repository and classification/retention rules.
- Synthetic test corpus and named business/security reviewers.

Do not infer that the existing UAT VM can host a model. The deployment manual describes that VM as a small shared UAT host; it is not an approved inference server.

## 9. Configuration and integration

No AI environment variables, endpoints, model files, vector index or AI migrations exist in the inspected baseline. Do not copy example values into a live environment.

The target integration should be:
1. User signs in through existing EFM-FIR authentication.
2. Existing API validates the bearer token and resolves current permissions.
3. AI endpoint checks the specific capability and record/document scope.
4. Deterministic service or ACL-filtered retrieval obtains only permitted data.
5. Local inference receives a minimized, redacted context.
6. Response is validated, source-linked and returned as an unapproved suggestion.
7. Audit metadata records actor, capability, model/version, source IDs, outcome and approval references without logging raw secrets or unnecessary sensitive content.

Database integration should initially be read-only for AI query paths. Prefer curated service methods or restricted views and a database role limited to SELECT on approved views/tables. Do not give the model or inference process direct database credentials.

## 10. Running and testing

This documentation phase does not add an AI service, endpoint or frontend page. Therefore there are no valid AI startup commands, model health checks or AI test commands yet.

For the existing application, use the checked-in setup documents and scripts. Do not run the backend test suite against any database containing real, development or UAT records: repository guidance states that the test fixture drops and rebuilds the configured test database's `public` schema. Confirm an isolated synthetic PostgreSQL target before any test execution.

AI acceptance must include:
- deterministic calculation reconciliation;
- source/reference correctness;
- role and record-scope isolation;
- prompt-injection and data-exfiltration testing;
- output validation and hallucination assessment;
- load, latency, resource and model-unavailable tests;
- human approval and audit verification.

## 11. Deployment, security, backup and recovery

Use separate developer, UAT and production environments. Production must be isolated, bank-controlled and approved by IT, Information Security, EFM, infrastructure, data/privacy and change-management authorities.

Back up the model manifest/configuration, approved document source and metadata, index/rebuild inputs, AI service configuration, application data and audit evidence under bank policy. Embedding indexes should be reproducible from approved source documents; a backup is not a substitute for source retention. Test restore and index rebuild in UAT. Roll back by disabling the AI route/service and returning users to existing EFM-FIR workflows; do not roll back or alter incident records.

## 12. Limitations and known gaps

- No AI code, model runtime, RAG index or AI API currently exists in the inspected repository.
- No complete ticket/department assignment workflow exists.
- Existing roles do not define department membership or external responder access.
- Existing audit is application-written; repository model comments state database-level append-only enforcement is not configured.
- Existing entity/victim permissions are field-sensitive; AI retrieval must preserve those distinctions.
- Existing incident statistics must preserve current filter semantics and currency separation.
- Hardware, model, licensing, retention, network topology and production host are not approved.
- Existing deployment documentation is environment-specific; verify the target host and commit before applying commands.

## 13. Troubleshooting principles

- If the model is unavailable, return a controlled service-unavailable response and preserve ordinary EFM-FIR functions.
- If authorization fails, deny retrieval; never retry with a broader service identity.
- If a source cannot be cited or its version is unknown, do not present the answer as policy guidance.
- If a statistic cannot be reconciled, label it unavailable rather than estimate it.
- If output validation fails, discard the response and record a safe error event.
- Never place credentials, raw customer identifiers or confidential incident narratives in diagnostic logs.

## 14. Maintenance and future enhancements

Maintain model/runtime patching, dependency scanning, model artifact provenance, periodic quality evaluation, retrieval-index refresh, document owner review, role recertification, audit review, backup/restore drills and resource monitoring.

Potential future work includes multilingual support after evaluation, approved document version comparison, analyst feedback, richer historical similarity, and department performance intelligence after the coordination workflow is operational.

## 15. Approval status

This document is an assessment baseline, not an implementation or production approval. Complete the Phase 2B business/security decision workshops before a time-boxed synthetic feasibility pilot. The pilot uses read-only analytics and an approved local model, with no production database, real incident data, ticket mutation, or communication integration.

The Phase C development-branch prototype and its precise limitations are documented in [Phase C Synthetic Prototype](PHASE_C_SYNTHETIC_PROTOTYPE.md). Its current response mode is deterministic and explicitly does not invoke an AI model.

Phase C.1 verification, security checks, model feasibility, and next-step hybrid design are documented in:

- [Phase C.1 Verification Report](PHASE_C1_VERIFICATION_REPORT.md)
- [Security Test Results](SECURITY_TEST_RESULTS.md)
- [Local AI Setup Guide](LOCAL_AI_SETUP_GUIDE.md)
- [AI Evaluation Results](AI_EVALUATION_RESULTS.md)

Phase C.1 ran 13 focused synthetic-only tests successfully without loading the repository's schema-dropping test fixture. UI runtime testing and model inference remain unverified; no Ollama model was installed or called.

## Phase D implementation status (26 November 2026)

**Current development status:** The Phase D synthetic prototype is implemented on `prototype/efm-intelligence-synthetic`; it is not merged, deployed, approved, or production-ready. The existing EFM Intelligence route now contains functional synthetic-only Assistant, Fraud Analytics, Coordination, Management Reports, and Report Import sections. Backend analytics use a fixed 22-record synthetic fixture. Existing authentication and permissions remain unchanged. Optional AI is disabled by default and falls back to deterministic analysis. Coordination state is process-local and resets on backend restart.

There is no live EFM retrieval, Clari5 connection, approved policy-document retrieval, real employee assignment, durable coordination workflow, or production AI model. See [Phase D Implementation Report](PHASE_D_IMPLEMENTATION_REPORT.md), [Demonstration User Guide](DEMONSTRATION_USER_GUIDE.md), [Local Setup and Run Guide](LOCAL_SETUP_AND_RUN_GUIDE.md), [AI Configuration Guide](AI_CONFIGURATION_GUIDE.md), [Security Implementation Notes](SECURITY_IMPLEMENTATION_NOTES.md), [Customization Guide](CUSTOMIZATION_GUIDE.md), and [Known Limitations](KNOWN_LIMITATIONS.md).

## Phase E validation status (26 November 2026)

Phase E inspected and validated the Phase D workspace before adding capabilities. The current focused synthetic backend/API test run is **25 passed, 0 failed**; Python compilation passed. The prototype now rejects a creator's attempt to review, return for clarification, or close their own coordination request; API-safe coordination output omits internal actor identifiers; optional Ollama URLs are restricted to loopback and redirects are blocked; and financial report previews preserve exact backend amount strings. Coordination reports have distinct request/due-date summaries and workbook rows.

This result does **not** constitute an authenticated browser walkthrough. No approved synthetic login account/browser harness or verified isolated PostgreSQL instance was available. The broader test fixture is destructive to its configured database schema and was not run. Ollama and `nvidia-smi` were unavailable, so no model inference or quality/security/performance evaluation occurred. Coordination remains process-local and resets on backend restart. No migrations, permissions, production records, live Clari5, deployment or merge were changed.

Phase E deliverables:

- [Validation report and 20-area matrix](PHASE_E_VALIDATION_REPORT.md)
- [Safe authenticated testing guide](AUTHENTICATED_TESTING_GUIDE.md)
- [Coordination persistence design](COORDINATION_PERSISTENCE_DESIGN.md)
- [AI evaluation report](AI_EVALUATION_REPORT.md)
- [UI/UX review](UI_UX_REVIEW.md)
- [15-minute management demonstration](MANAGEMENT_DEMONSTRATION_SCRIPT.md)
- [Business value and proposed KPIs](BUSINESS_VALUE_AND_KPI_FRAMEWORK.md)
- [Known limitations](PHASE_E_KNOWN_LIMITATIONS.md)

## Local management demonstration preparation (27 November 2026)

The Windows demo scripts guard the synthetic database, generate local-only secrets, seed two users with existing roles, and bind the app to loopback. Ollama is now verified locally with `qwen3.5:0.8b` and a loopback-only listener. A live FastAPI TestClient query passed through the route to Ollama and Python synthetic analytics. The model's structured analytical plan was valid JSON but failed semantic checks; Python therefore resolved the explicit period comparison, and the response identifies the deterministic plan fallback plus a real local AI qualitative explanation. Verified figures and source references remain server-calculated. Generated explanation text containing numeric values or source IDs is rejected.

This does not verify a real JWT login, PostgreSQL-backed demo setup, React browser journey, general model reliability, Amharic, or hardware performance. No local demo database was verified and no database connection was made for the inference test. See [Actual AI Test Results](ACTUAL_AI_TEST_RESULTS.md), [Final Demo Setup Guide](FINAL_DEMO_SETUP_GUIDE.md), and [troubleshooting](DEMO_TROUBLESHOOTING.md). The Ollama catalog lists the 0.8B tag around 1.2 to 1.3 GB; the official Qwen model card lists Apache-2.0. This is not Bank software approval or verification of the exact quantized artifact. `setup-demo.ps1 -EnableAI` performs preflight but never downloads a model.

## Context-aware assistant increment (27 November 2026)

The assistant now keeps a short-lived, authenticated-user-scoped **typed** conversation context in process memory. When the optional local model is available, it interprets the current question together with bounded prior context, proposes only an existing allowlisted capability, and can request a validated clarification. Python remains authoritative for calculations and source references; rejected or unavailable model plans use the clearly labelled deterministic fallback. Context expires after 30 minutes idle and does not survive backend restart. Increment 1 verification used mocked model responses; it does not establish live contextual Qwen quality or production suitability. See [Increment 1 Architecture](ARCHITECTURE.md), [Development and Testing](DEVELOPMENT_AND_TESTING.md), [Known Limitations](KNOWN_LIMITATIONS.md), and [AI Configuration Guide](AI_CONFIGURATION_GUIDE.md).

## MVP1 final stabilization (27 November 2026)

The System Administrator can request local AI enable/disable from the existing Intelligence page using the existing `system.health.manage` authorization. The server persists the requested demo state outside the repository, shares it across workers, audits accepted changes, and continues enforcing the 2 GiB memory threshold and loopback Ollama/model checks. AI unavailability no longer prevents the synthetic application from starting. Safe automated checks passed (**97 tests**, Python compilation, TypeScript/Vite build, PowerShell syntax, and configuration-selection/environment-restoration check); authenticated browser, live Ollama, PostgreSQL login, and UAT remain unverified. No database or UAT target was accessed. See [MVP1 Final Acceptance and UAT Report](MVP1_FINAL_ACCEPTANCE_AND_UAT_REPORT.md) for the deployment blocker and exact limitations.

## Increment 2 initial productization status (27 November 2026)

The workspace now has an overview with source/profile disclosure, permission-filtered capability descriptions, and clearer destinations for asking questions, historical analytics, coordination, reports, and synthetic report import. Backend synthetic routes now fail closed unless the trusted deployment configuration explicitly enables isolated demo mode. The existing Ollama HTTP logic is behind a small provider interface and exposes a bounded model digest/health latency. These changes do not add admin setting writes, model activation/training, durable coordination, new permissions, a database migration, production data retrieval, or a Clari5 connection. See [Increment 2 status](INCREMENT_2_IMPLEMENTATION_STATUS.md), [Architecture](ARCHITECTURE.md), and [Development and Testing](DEVELOPMENT_AND_TESTING.md).

## Increment 3 product and orchestration status (27 November 2026)

The Intelligence workspace now opens directly on the assistant and presents four business-focused sections: Intelligence, Historical Analysis, Department Coordination, and Reports & Briefings. Technical operating-profile and capability-catalogue detail was removed from the ordinary landing view; synthetic-source disclosure, model availability/fallback, evidence, and the existing server runtime gate remain. The synthetic report importer remains accessible under Reports & Briefings.

The bounded contextual planner can propose up to six distinct approved analytics operations for one request. The backend validates every operation against the permission-filtered capability set, checks that it was requested, enforces shared filters/periods and operation limits, then executes each operation through Python and returns per-operation evidence and citations. Relative reporting windows are resolved and validated by Python. No arbitrary SQL/tools or direct model data access were introduced. The model remains optional and only explains minimized verified results.

Focused backend/API tests passed (**63 passed, 0 failed**, one upstream deprecation warning); Python compilation and the frontend production build passed. `git diff --check` is being recorded in the final review. No full backend suite, database integration, authenticated browser walkthrough, responsive browser verification, or live Ollama planning evaluation was performed. No database, migration, permission, production configuration, Clari5, external AI or deployment change occurred. This is still synthetic-only development functionality. Admin configuration/model lifecycle and durable department-scoped coordination remain unavailable. See [Increment 3 implementation status](INCREMENT_3_IMPLEMENTATION_STATUS.md) for the exact scope and limitations.

## Increment 4 end-to-end MVP refinements (27 November 2026)

The authoritative workflow remains the existing authenticated `/api/intelligence-demo/query` route and orchestrator; no parallel conversation engine or calculation service was added. The response is now typed at the API boundary and explicitly reports whether a local model contributed, deterministic fallback was used, clarification was returned, or the model was not needed. Request timeout is bounded for local inference; failures preserve the question for explicit retry. Operational module ownership is documented in the [Increment 4 Implementation Report](INCREMENT_4_IMPLEMENTATION_REPORT.md).

Verification for this increment: focused unit/API file **71 passed, 0 failed**; frontend `npm run build` passed after sandbox process-spawn denial was resolved through approved execution. No PostgreSQL, browser or live Ollama evaluation was performed. No migration, role/permission, production, Clari5 or deployment change occurred.

## Master product evolution: Phase 0 and semantic foundation (27 November 2026)

The source-aligned Phase 0 assessment and phased risk plan are recorded in [Master Product Evolution Assessment](MASTER_PRODUCT_EVOLUTION_ASSESSMENT.md). A synthetic business-semantic registry now provides authoritative metric definitions, methods, source and limitations, dimensions/aliases, and permission-filtered question suggestions. These definitions are passed to the optional local model as bounded planning context. This is not an administrator-editable dictionary and does not activate non-synthetic retrieval. Durable coordination, Knowledge Centre, training lifecycle, and administration remain gated by bank workflow, data classification, permission, retention, infrastructure and database-testing decisions.

Verification for this slice: focused safe intelligence API suite **65 passed, 0 failed** (one upstream Starlette/httpx deprecation warning); Python compilation and `git diff --check` passed. No frontend source changed. No database integration, browser journey, or live Ollama evaluation was run for this slice.

## Operational assistant and Email Delivery continuation (1 December 2026)

The global chat now uses the authenticated operational `/api/intelligence/query` path for analytical questions and does not query the synthetic AI status/query endpoints. Supported questions use existing dashboard or department-scoped coordination services; unsupported questions remain unsupported and operational errors do not switch to demo data. The synthetic data workspace and its AI controls remain on the dedicated, clearly labelled workbench. System Administrators manage the single existing application-database source and approved capability switches from that workbench; the source must pass a connection test before activation. The source panel describes typed service domains rather than claiming an enforced SQL table allowlist.

An administrator-only Email Delivery section uses existing `system.health.manage` authorization, `SystemSetting` for non-secret SMTP configuration, TLS-only STARTTLS/SMTPS, and explicit connection/test-email actions. Password or OAuth2 access tokens are read only from server environment variables. This does not configure automatic notifications. See [Email Delivery Configuration](../EMAIL_DELIVERY_CONFIGURATION.md).

Focused verification for this continuation: database-independent operational/email tests **36 passed, 0 failed**; Python compilation passed; frontend helper/routing tests passed (**24 assertions**); TypeScript check and Vite production build passed. No database or mail server was contacted, no migrations were applied, and no live email was sent. Operational PostgreSQL and mail-server behavior remain unverified until an authorized administrator tests an approved environment.
