# Business Requirements — EFM Intelligence and Coordination Capabilities

**Status:** proposed requirements for EFM and bank-owner review; not approved or implemented.  
**Scope:** EFM Intelligence Agent, Departmental Coordination Engine, and Historical Fraud Intelligence.

## 1. Business boundary

EFM-FIR remains the bank's internal fraud incident registry. Clari5 remains responsible for its existing fraud monitoring, detection and alert management. The proposed capabilities must not create transaction monitoring/blocking, replace Clari5, or create a duplicate incident when follow-up work is assigned.

The three capabilities have separate operational authority:

- **AI assistance:** retrieves, summarizes and drafts from authorized sources; no autonomous decision or record change.
- **Deterministic coordination:** creates and manages incident-linked requests through approved human actions and explicit state transitions.
- **Historical intelligence:** computes metrics and retrieves comparisons from authorized records; association or similarity is not proof of wrongdoing.

## 2. Requirement status vocabulary

All requirements below are **PROPOSED**. “Must” means a requirement for a future approved implementation, not current behavior. Business definitions, permissions, retention and workflows remain pending approval.

## 3. EFM Intelligence Agent requirements

| ID | Requirement | Acceptance evidence |
|---|---|---|
| AI-01 | Authenticate through existing EFM-FIR identity and enforce an explicitly approved AI capability permission on the backend. | Direct API tests deny unauthenticated, revoked, and ungranted users before any retrieval/model call. |
| AI-02 | Restrict historical incident retrieval to the approved definition of confirmed fraud and the caller's permitted rows/fields. | Query plan/fixture tests prove filtering precedes model context creation; confirmation definition approved. |
| AI-03 | Answer supported natural-language questions using deterministic queries for counts, amounts, date ranges and categories. | Results reconcile exactly to known synthetic fixtures; currency totals are separate. |
| AI-04 | Summarize authorized incident records and compare categories/methods without inventing facts. | Claim-by-claim citations map to returned source IDs; unsupported questions abstain or ask for clarification. |
| AI-05 | Draft management reports and operational knowledge responses using approved sources. | Draft label, as-of date, filter/definition disclosure and source links are shown; human edits/approval remain required. |
| AI-06 | Retrieve only current, approved documents visible to the user. | ACL filtering occurs before retrieval; each citation includes title/version/effective date/section and is reauthorized on open. |
| AI-07 | Treat prompts and retrieved material as untrusted content. | Injection tests cannot change scope, system instructions, or invoke code/SQL/tools. |
| AI-08 | Never autonomously confirm/reverse fraud, edit source records, assign work, send communications, escalate or close. | API and UI contain no model-authorized mutation path; regression tests show no state change after query. |
| AI-09 | Record privacy-minimized interaction audit metadata. | Actor/time/capability/model/source references/outcome recorded; raw sensitive prompts are not stored by default. |
| AI-10 | Fail safely when model, retrieval, audit or database services fail. | Controlled error/abstention; existing EFM-FIR functions remain available; no fabricated cached answer. |

## 4. Departmental Coordination Engine requirements

| ID | Requirement | Acceptance evidence |
|---|---|---|
| CE-01 | Create an action request only under an existing incident; preserve one incident as the parent record. | Every ticket has a valid parent incident and cannot create/duplicate incident records. |
| CE-02 | Capture request/deliverable, department, coordinator/responder where applicable, priority, creation time and due date. | Required-field rules match the approved process; time zone and working calendar are testable. |
| CE-03 | Enforce department and ticket-level read/write access at every API call. | Cross-department and unassigned-user direct API tests are denied without existence leakage. |
| CE-04 | Preserve assignment and reassignment history, prior owners, actor, timestamp and reason. | Reassignment creates immutable history; old actor/destination remains inspectable by authorized roles. |
| CE-05 | Allow versioned departmental responses and evidence references. | Prior response versions remain available; file metadata, scanning, classification and permissions are enforced. |
| CE-06 | Allow an authorized reviewer to accept a response or return it for clarification with a reason. | Valid transitions are enforced; unauthorized/self-review attempts fail under approved segregation rules. |
| CE-07 | Identify due and overdue work using approved calendar/SLA rules. | Synthetic boundary tests cover weekends, holidays, pauses and reassignment. |
| CE-08 | Reminders/escalations follow approved deterministic triggers and are auditable. | Each trigger, recipient, attempt and outcome is recorded; no duplicate message on retry. |
| CE-09 | A ticket response/acceptance/closure never implicitly changes incident confirmation or incident closure. | Tests prove ticket transition cannot change incident status/confirmation fields. |
| CE-10 | Ticket closure requires approved authority, reason and maker-checker where policy requires it. | Role and identity conflict tests enforce the approved closure matrix. |
| CE-11 | Maintain an understandable status timeline and audit history. | Authorized user can reconstruct creation, assignment, response, clarification, escalation and closure. |
| CE-12 | Keep the engine operational if the AI service is unavailable. | Coordination create/read/respond workflows pass with model endpoint disabled. |

The workflow status names, authority and transition graph are not yet approved. The sequence in Phase 2 Architecture Validation is a workshop proposal only.

## 5. Historical Fraud Intelligence requirements

| ID | Requirement | Acceptance evidence |
|---|---|---|
| HI-01 | Provide deterministic incident/category/channel/date summaries using approved definitions. | Synthetic result reconciliation and reproducible filters. |
| HI-02 | Preserve original currency and never combine currencies without approved exchange rates. | Tests with multiple currencies show separate totals. |
| HI-03 | Similar-record retrieval explains why records were returned. | Each result reports matching fields/dimensions and source; no guilt or common-actor claim. |
| HI-04 | Trend language describes observed registry data, not proven fraud patterns or causation. | Copy review and adversarial output tests prevent unsupported assertions. |
| HI-05 | Department response performance is available only after coordination data is sufficiently complete and measures are approved. | Approved numerator, denominator, calendar, exclusions and small-sample policy reconcile to fixtures. |
| HI-06 | Drill-down and exports reapply record and field access. | Direct record links/export tests deny unauthorized records. |

## 6. Cross-cutting business requirements

- Preserve existing incident IDs, relationships, records, lifecycle, and Clari5 references.
- Reuse the existing authentication and backend authorization architecture; do not infer that frontend hiding is security.
- Preserve sensitive-data encryption, masking and exact-match controls.
- Keep ticket status separate from incident status and `is_confirmed_fraud`.
- Store timestamps consistently and present dates using an approved bank timezone/calendar.
- Keep audit records privacy-minimized, protected and retained under an approved records schedule.
- Make generated text visibly advisory and require human review for formal use.
- Provide a kill switch for AI without interrupting ordinary EFM-FIR operations.
- Use synthetic records and synthetic policy documents exclusively in the proposed pilot.
- No production-data access, migration, permission changes, model procurement or deployment without separate approval.

## 7. Business acceptance roles

EFM owns use-case definitions, incident confirmation terminology, request/response standards and user acceptance. IT/IAM owns identity and integration. Data/document owners approve source access and meanings. Information Security approves security posture and testing. DBA, Infrastructure, Privacy/Legal/Compliance and Change Management approve their respective data, hosting, legal and release controls. Names and delegated authority remain to be assigned.
