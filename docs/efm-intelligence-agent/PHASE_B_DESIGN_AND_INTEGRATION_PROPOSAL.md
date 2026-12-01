# Phase B — Integrated Product, Source and AI Design Proposal

**Purpose:** present the proposed architecture, source access, navigation, dashboard and EFM Intelligence workspace for review before a synthetic prototype.  
**Status:** proposal only; not approved or implemented.  
**Assessment date:** 26 November 2026

## 1. Decisions and evidence labels

- **EXISTING / SOURCE VERIFIED:** observed in checked-in code; it does not prove that the deployed environment matches this branch.
- **PROPOSED:** future experience or technical behavior for review.
- **APPROVAL REQUIRED:** a bank policy, vendor, security, architecture, data, procurement or management decision is needed.
- **NOT VERIFIED:** requires access to the bank's deployed Clari5, vendor agreement, infrastructure or a running system. No such access occurred for this proposal.

This phase is design-only. It does not add a page, menu entry, API, source connector, dependency, model, permission, database object or deployment change. The working tree's earlier management-package documentation is retained.

## 2. Product boundary and recommended architecture

### 2.1 Three capability areas, one authenticated product

1. **EFM Intelligence Assistant** — one conversational UI with bounded modes for EFM-FIR retrieval, authorized Clari5 report reading, approved knowledge Q&A, historical comparisons and draft preparation. These are capabilities within one assistant, not independent autonomous agents.
2. **Departmental Coordination Engine** — a separate, deterministic workflow linked to an existing EFM-FIR incident. Requests, assignments, responses, clarification, reminders and escalations are human-governed. It is independent of model availability and is not a generic incident creation path.
3. **Historical Fraud Intelligence** — deterministic filters, reconciled reports and explainable record comparisons. It can call the assistant for a cited draft, but remains usable without AI.

EFM-FIR stays the incident registry and business identity boundary. Clari5 remains the fraud monitoring and alert-management platform. Clari5 alerts and reports remain monitoring evidence; they do not become confirmed incidents merely because they are retrieved. There is no automatic incident creation, status change, ticket assignment, escalation or closure from any AI output.

### 2.2 Simple adapter architecture

```mermaid
flowchart LR
  UI[Existing React application] --> API[Existing FastAPI API / JWT / RBAC]
  API --> AUTH[Capability + row + field authorization]
  AUTH --> ORCH[One bounded assistant orchestrator]
  ORCH --> EFMS[EFM-FIR authorized service adapter]
  ORCH --> C5X[Clari5 approved report import adapter]
  ORCH --> C5DB[Optional approved Clari5 reporting-view adapter]
  ORCH --> DOCS[Approved knowledge document adapter]
  EFMS --> PKG[Source-tagged evidence package]
  C5X --> PKG
  C5DB --> PKG
  DOCS --> PKG
  PKG --> MODEL[Private local model runtime]
  MODEL --> VALIDATE[Validate schema, citations, source scope and output]
  VALIDATE --> API
  ORCH --> AUDIT[Minimal AI interaction audit]
  COORD[Deterministic coordination service] --> API
```

All source access is through server-side adapters and approved application services. The model receives only the minimally necessary, previously authorized evidence package. It receives no production database credentials, SQL execution capability, shell, browser, public search, or unrestricted network tools. Source adapters are responsible for provenance and authorization; the prompt is not an authorization mechanism.

### 2.3 Source envelope

Every source result passed to the assistant or shown in a result card should preserve:

| Field | Purpose |
|---|---|
| `source_system` and source class | Keep `EFM-FIR incident`, `Clari5 alert/report/statistic`, and `institutional document` distinct. |
| Original source reference | Incident ID, report ID/filename + page/row, or document ID/version/section. |
| Retrieved/imported timestamp | Say when the application received the material; distinct from incident/report period. |
| Source period / event date | Explain the time represented by a monitoring report or incident. |
| Data classification and authorized scope | Enforce permission before retrieval and disclose classification label where appropriate. |
| Freshness state | Current as-of, scheduled lag, stale, or unknown based on source-specific policy. |
| Source integrity/quality | Import validation, file hash, schema version, completeness warnings, or query-view timestamp. |
| Reliability note | State whether this is an approved registry record, an imported report snapshot, or approved policy. Do not reduce reliability to a model-generated score. |

The user interface should cite sources by identity and date. Do not blend Clari5 monitoring counts into EFM-FIR confirmed-incident totals. Cross-source comparisons must show the two populations and periods separately and use wording such as “possible relationship for human review,” never “same fraud” or causation without an approved determination.

## 3. Clari5 information access feasibility

### Assessment boundary

No Wegagen Clari5 instance, contract, vendor API guide, reporting catalog, authentication configuration, database schema, or service account was accessed. Public product material describes Clari5 capabilities but does not establish which export, API, report or database interface Wegagen has licensed or enabled. This is therefore a feasibility and approval framework, not confirmation that a method is available. **NOT VERIFIED / APPROVAL REQUIRED.**

| Order | Method | Feasibility and business use | Security / maintenance | Cost and recommendation |
|---|---|---|---|---|
| A | Approved Excel/CSV/PDF report or scheduled extract | Best first option. Start with a small, defined set of management/alert summary reports. The source owner exports through normal authorized Clari5 functions; EFM-FIR imports a report snapshot with original report reference, file checksum, reporting period, import time, parser/schema version and validation status. | Lowest integration privilege; still requires approved transfer/storage, classification, malware scanning, access control, retention and freshness labeling. Formats can change; quarantine malformed/ambiguous files. Never use EFM-FIR's incident importer to create incidents from these reports. | Usually lowest initial build and operating cost; can be manual or scheduled. Recommended first source pilot. Reports and fields require Clari5 owner/vendor approval. |
| B | Dedicated read-only reporting database access | Consider only if exports cannot meet approved refresh/report needs. Use explicitly approved reporting views or replica, separate read-only identity, schema/column allowlist, parameterized queries, query timeouts/row limits, network allowlisting, database activity logging and revocation. | Highest data-access and operational risk of these options; must avoid online monitoring/decision tables, PII and sensitive operational tables unless separately approved. Vendor support, load impact, schema/version coupling and DBA monitoring must be assessed. | Higher initial/ongoing DBA, network, vendor and support cost. Potentially fresher and less manual. Requires written EFM, Clari5 owner/vendor, DBA, IT Security and data-owner approval. No direct production DB access is approved by this design. |
| C | Authorized browser-based report reader | Last resort only where normal exports and supported reporting views are unavailable and both the bank and vendor expressly authorize automation. Prefer a vendor-supported reporting API or export schedule instead of browser automation. | Fragile against UI changes and session/MFA policy. Must use a dedicated least-privilege service identity, approved secrets vault, recorded access, fixed report-only paths, rate limits and human-readable run logs. No auth/MFA/CAPTCHA bypass, session theft, restricted-screen automation, credential in code, or user-credential sharing. Automation must stop when MFA or policy requires a human. | Medium/high maintenance and security review costs; uncertain vendor support. Not recommended for the initial pilot. Username/password possession alone is not authorization. |

**Recommended sequence:** Method A first; Method B only when a documented need and approved views exist; Method C only after explicit written vendor and bank authorization. If none is approved, the Clari5 source remains unavailable in the assistant and no disabled/fake source should appear as connected.

### Report import behavior

- Store an immutable reference to the original approved report file in bank-approved controlled storage, plus SHA-256, source/report type, reporting period, import actor/time, source owner, classification and parser version.
- Parse into a source-specific Clari5 observation/report representation. Do not map a monitoring alert to EFM-FIR `Incident`, confirmed fraud, victim, entity or task automatically.
- Preserve original wording and values when normalization fails. Show row/page-level import warnings and quarantine unsupported formats; do not silently drop columns or alerts.
- Make refresh cadence visible. A report's `retrieved_at` is not the report's `period_end` and neither implies real-time monitoring.
- Re-import idempotently using approved report identity plus content hash; version changed reports instead of overwriting prior source evidence.
- Restrict source report visibility and exports through Clari5-source permissions separate from EFM-FIR incident and victim permissions.

Public material from Clari5 describes reporting products and integrations, but this does not verify Wegagen deployment entitlements or provide an approved technical interface. For example, [Clari5 Regulatory Reporting Application](https://www.clari5.com/regulatory-reporting-application/) describes integration with case/alert management for alert-based reporting. This supports only that reporting/integration capabilities are marketed, not that this application may connect or that an API/database path is available.

## 4. Existing interface and business workflow assessment

### Existing UI observed in source

| Area | Existing behavior observed | Design implication |
|---|---|---|
| Shared layout | Wegagen logo, EFM-FIR identity, fixed collapsible sidebar, responsive mobile navigation, breadcrumb, signed-in user/roles and logout. Main navigation is permission-filtered from the current permission list. | Retain shell and tokens; avoid a separate AI microsite or new identity/session. |
| Visual system | Orange `#FF6600`, deep blue `#00334E`, slate `#64748B`, white, Inter/system sans, restrained semantic status colors. Shared `PageHeader`, `Card`, table, loading, error, empty and pagination components exist. | Use these components and brand tokens; no new design system or decorative AI gradients. |
| Dashboard | Filterable registered/submitted/review/confirmed KPIs, additional metrics, currency-separated financial totals, monthly/category/severity charts, work queues and recent incidents. Several dashboard links drill into the registry. | Preserve data definitions and drill-down; reduce repeated metrics and clearly partition any Clari5 reports from EFM-FIR totals. Do not imply new department metrics before coordination data exists. |
| Incident Registry | Registration, historical Excel/CSV import with mapping/preview/row results, filters and pagination. | Keep as the authoritative incident entry point. Clari5 report ingestion must be a separate source path and never reuse incident creation semantics. |
| Historical Intelligence | Existing cross-record searches for incidents, people/entities, victims and exact indicator matches, with relationship notes and links. | Keep as record discovery. Use it for source-aware historical comparison entry points. |
| Indicators | `/indicators` and detail route exist, but top-level sidebar item is absent; indicator search and management are contextual. | Keep contextual entry in incident/profile and Historical Intelligence; do not add a duplicate top-level destination unless acceptance shows the workflow cannot be found. |
| Authorization | `ProtectedRoute`/sidebar use frontend permission list; API uses backend auth/permission dependencies. Five roles are existing. | Sidebar is discoverability only; every AI/source/coordination API needs backend authorization and resource scope. |
| Coordination | Assigned officer, reporting department, notes and follow-up date provide partial context; no complete departmental request lifecycle/routes/pages were found. | Do not show operational “My Assignments”, “Pending Responses” or “Follow-ups” as live menu items until implemented and permissioned. |
| EFM Intelligence | No assistant page, route, API, model runtime or source adapter exists in inspected source. | New workspace remains a proposal. |

## 5. Navigation proposal

The proposal keeps current working routes and adds only one future workspace entry per functional capability. The existing role permissions remain the source for visibility until approval; all proposed additions need explicit grants and protected APIs before they can be linked.

| Group | Navigation item | Status | Destination / notes |
|---|---|---|---|
| Workspace | Dashboard | Existing | `/` |
| Workspace | EFM Intelligence | Proposed | New `/assistant` only after Phase D implementation and access approval. |
| Fraud Records | Incident Registry | Existing | `/incidents`; registration remains here. |
| Fraud Records | Historical Intelligence | Existing | `/intelligence`; cross-record retrieval and comparison. Do not add a separate “Historical Records” page duplicating it. |
| Parties | People & Organizations | Existing | `/entities` |
| Parties | Victim Registry | Existing | `/victims`; separate privacy/domain boundary retained. |
| Coordination | Departmental Requests | Proposed | One future landing route, e.g. `/coordination`, containing `My Assignments`, `Requests`, `Pending Responses`, and `Follow-ups` as permission-scoped views/tabs, not four duplicated sidebar routes. |
| Management | Reports & Analytics | Existing | `/reports` |
| Administration | Reference Data, Audit Trail, User and Role Management, System Status | Existing | Preserve present routes and current permission gates. |

**Keep contextual:** Identifiers & Indicators, incident-associated parties, victims, and source-linked AI actions should be reached from relevant incident/profile/intelligence contexts. The indicator registry/search remains functional via its existing route and access controls, but does not need its own top-level destination on current evidence.

**Menu policy:** no placeholder, disabled-feature link, or fake route. A future navigation item is added only in the same release as its real page, backend authorization, empty/error/loading states, tests and role visibility. When a user lacks source permission, hide the source selector/action and also deny the API.

## 6. Dashboard design direction

Do not replace the dashboard's functioning metrics. Refine its hierarchy around operational awareness and traceable management totals.

### Proposed hierarchy

1. **Header row:** “Dashboard”, one-sentence purpose, data-as-of time and concise actions (`Register Incident` if permitted, `Open Reports`).
2. **Filter strip:** date range and core category/status filters visible; branch/channel/severity under a compact “More filters” disclosure. Show active-filter chips and a single Reset action. Filters apply consistently to all EFM-FIR incident cards/charts/recent lists. Clari5 reports use their own source period/filter state and do not silently share EFM filters.
3. **Primary measures:** 3–4 existing, non-duplicative indicators: registered incidents, submitted/under review, confirmed incidents under approved definition, plus financial exposure displayed as separate currency rows rather than one card sum. Use the existing `is_confirmed_fraud` metric only after business definition is accepted.
4. **Action queues:** existing review/follow-up queues remain prominent. Future departmental overdue items appear only after the engine exists; distinguish source and owner.
5. **Patterns and financials:** incident volume trend, category distribution, and loss/recovery by currency. Labels include period and the click target opens matching records/report filter. Keep the current currency separation.
6. **Recent records:** compact table, linked incident IDs and empty/error states. If displaying source imports, label them “Clari5 report snapshots” and show report period/import time separately.

### Low-fidelity direction

```text
Dashboard                                      As of [timestamp]  [Register] [Reports]
[Detection period] [Category] [Status] [More filters…]                [Reset]
[Registered]          [Submitted]            [Under review]           [Confirmed*]
*Definition and applied filters available

Outstanding EFM work                                      Financial totals by currency
[Needs review 18] [Follow-up due 6]                       ETB loss / recovered / net
                                                        USD loss / recovered / net
Incidents by month      Fraud categories                  (never combined)
[linked chart]          [linked chart]

Recent EFM-FIR incidents                                  Clari5 report snapshots (if authorized)
[reference | date | category | branch | status]           [source | period | imported | freshness]
```

No alert rate, prevention rate, causal pattern, or department performance KPI is introduced. Clari5 management statistics, if later enabled, live in a clearly separate source section and keep the publisher's definitions.

## 7. EFM Intelligence workspace design

### Core interaction

Use a focused workspace with source/permission controls adjacent to the query box and cited results. Avoid a “chatbot mascot,” AI score ring, animated background or model settings visible to ordinary business users.

```text
EFM Intelligence                                              [New question]
Search approved information and receive a cited draft. Verify sources before use.

Sources available to you: [x EFM-FIR] [ ] Clari5 reports [x Approved knowledge]
Clari5 appears only when the source is approved and this user is authorized.

Suggested questions:
[Summarize confirmed incidents this quarter] [Compare periods] [Find similar records]

Ask a question about authorized information...
[____________________________________________________________] [Ask]

Answer · Advisory draft · Generated [time] · Data as of [source-specific time]
Evidence coverage: [Sufficient / Partial / Insufficient]   Limitations: [short text]
[answer text with citation markers]

Sources
EFM-FIR · WEG-... · [recorded date] · confirmed state as recorded · [Open authorized record]
Clari5 · [report title/ref] · period [from–to] · imported [timestamp] · [Open report]
Knowledge · [document title] · version/effective date · section/page · [Open permitted document]

[Copy] [Export draft — permission required] [Was this useful?]
```

### Source behavior and trust display

- Source selector is a server-validated filter. It never grants access.
- Each citation retains source class, original reference, period, retrieval timestamp and freshness/validation state.
- Display “confirmed fraud” only for an EFM-FIR record whose status qualifies under an approved definition. A Clari5 alert remains an alert; an imported report remains a report snapshot.
- Avoid subjective model confidence percentages. Prefer evidence coverage, citation completeness, freshness and explicit limitations, each based on deterministic checks.
- Search results and citations are scoped before model inference and reauthorized when opened. Counts cannot reveal inaccessible sources.
- Conversation history is session-only for the prototype. Persistent history, copy/export, user feedback retention and deletion require records/privacy approval.
- Always label summaries/reports/communications as drafts. The user must review and independently perform any authorized downstream operation.

### Suggested questions (guarded by available source)

- “Summarize confirmed incidents registered this quarter.” (EFM-FIR only; approved dates/definition)
- “What fraud categories were most frequently recorded?” (deterministic count and denominator)
- “Summarize the latest approved Clari5 monitoring report.” (only when approved reports imported and permitted)
- “Compare the available monitoring report with EFM-FIR confirmed incident trends.” (side-by-side periods and populations; no causal claim)
- “Find historical incidents with similar recorded characteristics.” (criteria visible; no common-actor conclusion)
- “Draft an executive summary with sources.” (draft, sources and data-as-of shown)

If a source is not connected, do not offer its question chip. If a question combines sources, the response must identify where each fact came from and which source periods differ.

## 8. Contextual assistant actions

Show no more than the action relevant to the page and current selection. Keep it secondary to the existing business task.

| Existing/proposed page | Proposed action | Permission and behavior |
|---|---|---|
| Dashboard | “Draft commentary on these results” | Existing report-view permission plus future AI draft grant; uses currently applied filters, deterministic data and citations. |
| Incident Details | “Summarize this incident” / “Find similar historical records” | Only incident view plus approved record/field scope; never include restricted victim values. Similar-record results are navigational evidence, not findings. |
| Historical Intelligence | “Compare this period” / “Prepare intelligence brief” | Reuses selected search filters; source references shown; do not duplicate the search interface. |
| Reports | “Draft management commentary” | Uses generated report ID/filter snapshot; never silently export or alter report. |
| Departmental Requests (future) | “Draft follow-up” / “Summarize response” | Only after ticket workflow exists; draft only, assignee/scope rechecked; no send/escalation action by model. |

All actions are **proposed**. No contextual AI buttons currently exist. Do not add them to every page.

## 9. Local inference recommendation for a synthetic prototype

Use a small adapter contract in FastAPI and compare model artifacts rather than binding application code to one vendor runtime. Carry forward the candidate comparison in [Phase 2 Architecture Validation](PHASE_2_ARCHITECTURE_VALIDATION.md): Qwen3-14B (Apache-2.0 model card), Gemma 3 12B (Gemma-specific terms), and Mistral Small 3.1 24B (Apache-2.0 card; larger hardware envelope). Amharic quality, structured output, citation accuracy, latency and artifact/license acceptability must be tested; none was tested on bank tasks here.

| Option | Prototype fit | Security/operations note | Recommendation |
|---|---|---|---|
| Ollama | Easiest local feasibility runtime; simple local API/model lifecycle. | Official docs state local requests need no auth and default bind is `127.0.0.1:11434`; `OLLAMA_HOST` changes bind. Disable cloud capability, keep loopback for same-host synthetic prototype and never expose raw API to browser/network. | Candidate for the quickest isolated synthetic prototype if IT approves and cloud features are disabled. |
| llama.cpp server | Lightweight CPU/GPU option, quantized GGUF, schema-constrained output support. | Must pin build/model compatibility, lock CORS/tools and bind local; throughput/operations need testing. | Candidate if lower runtime overhead or CPU/offline operation is more important. |
| vLLM | GPU-oriented serving with OpenAI-compatible endpoints and concurrency features. | Larger CUDA/GPU operational footprint; secure API/auth/network externally; avoid features not required. | Consider only if measured concurrency requires it. |

Do not install any runtime/model in this phase. For a later production design, a local model API that does not authenticate requests cannot be exposed directly across subnets. Put inference behind an authenticated private service boundary (e.g., network restriction plus service identity/mTLS gateway) or co-locate with tightly restricted loopback access. Exact hosting must fit infrastructure capacity; the existing EFM-FIR host is not presumed adequate.

## 10. Phase C synthetic prototype plan

Only after approval of the scope, test boundary, model artifact/license, service ownership and security controls:

1. Create an isolated prototype branch/environment using synthetic incidents, synthetic Clari5-style CSV/XLSX/PDF snapshots and synthetic approved-style policy documents. No production, UAT or customer data.
2. Build a non-mutating adapter interface for EFM-FIR test fixture reads, Clari5 report upload/validation and synthetic knowledge retrieval. Do not connect to live systems.
3. Demonstrate source envelopes and source-specific citations/freshness; distinguish confirmed incident, monitoring alert, statistic and document.
4. Provide one source-aware assistant workspace mock/prototype and one dashboard design prototype using existing Tailwind tokens/components. No production navigation route until useful end-to-end behavior exists.
5. Implement deterministic metric functions in the prototype harness; do not allow model-generated SQL.
6. Test source-level auth denial, object-scope denial, prompt injection, source mismatch, stale report, malformed import, citations, multiple currencies, failure/fallback, and no-mutation behavior.
7. Measure pilot KPIs in `PILOT_SCOPE_AND_ACCEPTANCE_CRITERIA.md`; include user correction time and resource usage.
8. Conduct coordination tabletop only; implement the engine later as its approved independent workstream.

**Go/no-go:** zero unauthorized retrieval; no unsupported/fabricated source reference in the approved gold set; deterministic results reconcile; no Clari5 report auto-creates an incident; runtime is offline/private; model failure leaves EFM-FIR unaffected; named EFM and Information Security reviewers accept results. These proposed gates require approval before testing begins.

## 11. Approval items for design review

1. Accept/revise the three-capability model and keep AI, coordination and analytics independently operable.
2. Accept report exports as the preferred first Clari5 method; authorize no live source until the Clari5 owner/vendor confirms permitted reports and transfer procedure.
3. Decide whether to investigate a read-only reporting view only if approved exports are inadequate.
4. Decline browser automation by default; any exception requires explicit bank and Clari5 vendor authorization and security review.
5. Accept/revise the sidebar grouping; keep new destinations invisible until their pages, APIs, permissions and workflows are implemented.
6. Approve dashboard measure definitions and whether existing `is_confirmed_fraud` is authoritative for the label “confirmed fraud.”
7. Approve source/data classifications and user-to-source permission matrix before prototype data enters the model.
8. Approve candidate model/runtime evaluation, synthetic test host and KPI targets; no model procurement is requested.
9. Confirm conversation retention, citations, copy/export and audit policy.
10. Appoint design/business/security reviewers and decide whether the public GitHub repository status is authorized.

## 12. Primary references

- [Qwen3-14B model card](https://huggingface.co/Qwen/Qwen3-14B) — license metadata, language/context claims; model task quality remains to be tested.
- [Gemma 3 12B model card](https://huggingface.co/google/gemma-3-12b-it) — model details and Gemma terms.
- [Mistral Small 3.1 24B model card](https://huggingface.co/mistralai/Mistral-Small-3.1-24B-Instruct-2503) — model details, context, language list and license metadata.
- [Ollama API introduction](https://github.com/ollama/ollama/blob/main/docs/api/introduction.mdx), [FAQ](https://github.com/ollama/ollama/blob/main/docs/faq.mdx) — local API/auth and network binding.
- [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) — local inference and server features.
- [vLLM serving documentation](https://docs.vllm.ai/en/stable/serving/openai_compatible_server/) — serving API capabilities.
- [Clari5 Regulatory Reporting Application](https://www.clari5.com/regulatory-reporting-application/) — vendor public product description only; not a Wegagen integration contract.
