# EFM-FIR Case Management and Department Coordination Assessment

**Assessment date:** 24 November 2026
**Status:** Source-based assessment and proposal only. No application code, roles, permissions, records, schema, or migrations were changed for this assessment.

## Executive assessment

EFM-FIR already provides a useful incident-centered registry: an incident has a permanent registry ID, classification, financial impact, current status, registrar, linked victims/entities/indicators, status history, and audit references. It also has draft submission, review/status transitions, confirmation changes, and historical import.

It does **not** currently provide the proposed departmental case-coordination capability. There is no Department directory or user-to-department membership, no department assignment/task API or page, no department-scoped access, no response submission/review/return workflow, no reassignment history, no escalation mechanism, and no functioning evidence upload/download workflow. Some model fields suggest earlier investigation-related intent, but they are not connected to working business operations.

The recommended direction is to extend each existing Incident as the central fraud case record. Do not create a second case record or duplicate the incident. Add controlled, auditable work assignments beneath it. EFM-FIR should coordinate and document departmental work while Clari5 remains separate; there should be no detection, alert generation, automated transaction monitoring, or required Clari5 integration.

This is a material business-scope change, not a cosmetic phase. It requires approved operating policy, role/data-scope design, forward-only migrations, API/UI implementation, and end-to-end acceptance before use with live information.

## 1. Repository and evidence reviewed

Inspected the current source tree, README and phase/status/roadmap material; backend models, APIs, schemas, services, permission catalog, authentication dependencies, test inventory and migrations; frontend routes, navigation and current incident pages; and the technical audit, business decisions, deployment readiness, role-access documents, Phase 3 design, Phase 5 business review, import decision paper, and UAT plan. `.env` contents were not accessed. No database was queried.

Relevant implementation locations:

- Incident record/workflow: `backend/app/models/incident.py`, `backend/app/schemas/incident.py`, `backend/app/api/incidents.py`, `backend/app/services/incidents.py`.
- Current reference and user administration: `backend/app/models/reference.py`, `backend/app/models/access.py`, `backend/app/api/reference.py`, `backend/app/api/users.py`, `backend/app/services/users.py`.
- Roles and enforcement: `backend/app/core/permissions.py`, `backend/app/api/deps.py`, `backend/app/services/rbac.py`.
- Dashboard/report/audit: `backend/app/services/dashboard.py`, `backend/app/api/dashboard.py`, `backend/app/api/reports.py`, `backend/app/api/audit.py`, `backend/app/services/audit.py`.
- Frontend: `frontend/src/App.tsx`, `frontend/src/components/navigation.ts`, `frontend/src/pages/IncidentRegistry.tsx`, `RegisterIncident.tsx`, `IncidentDetails.tsx`, `Dashboard.tsx`, `Reports.tsx`, `AdminUsers.tsx`, and `ReferenceData.tsx`.
- Test suite: `backend/tests/test_incidents.py`, `test_rbac.py`, `test_users.py`, `test_dashboard.py`, `test_reports.py`, `test_historical_intelligence.py`, and `test_incident_import.py`.
- Migration scripts present: `0001` through `0007`; `0007` is the script head in the checked-in tree. The database's applied revision was not queried, so its current revision is **unverified**.

The repository has pre-existing staged changes related to historical import (`IMPLEMENTATION_CHECKLIST.md`, `PHASE_STATUS.md`, `UAT_TEST_PLAN.md`, `backend/app/services/incident_import.py`, and its tests). They were left untouched.

## 2. Current system capabilities

| Business area | Verified current capability | Limitation for proposed case coordination |
|---|---|---|
| Incident intake | Authorized users create incidents; backend allocates IDs; draft save and registrar-only submission exist | No coordinated departmental work items are created from an incident |
| Incident lifecycle | Backend validates configured transitions, stores status history, supports submission, review/status changes, confirmation/reversal, and reopening through status rules | `incident.review` is a shared permission for several transitions, including close; no separate closure approval or task-completion gate |
| Incident ownership | `assigned_officer_id` exists and detail can display an assigned officer | No assignment API/UI or assignment history; it is not used as a record-scope check |
| Investigation documentation | `InvestigationNote` model contains incident, note type, body, follow-up date, author, and timestamp | No note API/UI/service was found. Dashboard queries follow-up dates from this table, but users have no implemented way to maintain those entries |
| Evidence | `EvidenceMetadata` stores incident, filename, storage key, content type, hash, uploader and time | Metadata-only model; no evidence API, upload/download path, storage adapter, authorization check, or task-response relationship was found |
| Parties and indicators | Separate victim/entity/indicator models and links support historical incident associations and protected exact lookup | These are intelligence relationships, not department assignment or task ownership |
| Departments and employees | App users, roles, branches, and fraud references exist | No department table, department membership, department head/coordinator mapping, or employee-to-department authorization |
| Reports and dashboard | Incident, status, classification, financial and historical summaries/exports exist | No assigned-task, overdue departmental response, departmental workload, return-for-clarification, or response-completion data source |
| Audit | Application events record many incident/profile/user actions and actor/target references | Audit table has no database-enforced append-only/tamper-evident control. No task lifecycle events exist yet |
| Access control | Backend permission dependencies enforce the current role catalog; frontend route/menu visibility follows permissions | No department/resource scoping. Current incident list/detail and edit/review access is broadly permission-based |

Models `InvestigationNote`, `EvidenceMetadata`, `RelatedIncident`, `Incident.assigned_officer_id`, `Incident.reporting_department`, and `Incident.investigation_status` should not be mistaken for complete workflows. `reporting_department` and `investigation_status` are fields, not controlled departmental assignment records or state machines.

## 3. Existing features that can be reused

1. **Incident is the correct aggregate root.** Keep the unique Incident Registry ID and existing incident row; departmental work must reference its UUID and registry ID.
2. **Status history and audit patterns** can inform immutable task event and closure history, but require stronger coverage and integrity controls.
3. **User accounts and backend permission dependencies** are a foundation for named employee accountability, once department membership and resource checks are added.
4. **Reference administration** offers patterns for managed values. A bank-approved Department directory is a new reference domain; it cannot safely be represented by Branch or by free-text `reporting_department`.
5. **Existing financial and party models** can remain related to the same incident. Department access must be separately scoped and must not automatically reveal victim PII, indicators, or all linked profiles.
6. **Existing dashboard/report infrastructure** can be extended with task-backed queries after workflow definitions are approved.

## 4. Business capabilities missing or incomplete

- Create, assign, accept, delegate, reassign, pause, submit, return, resubmit, complete, cancel, and audit departmental responsibilities.
- Support multiple concurrent tasks under one incident, with a primary responsible department distinguished from supporting departments.
- Validate that the selected coordinator and employee are active members of the selected department.
- Preserve the prior assignee, department, due date, status, reason, and actor during reassignment or correction.
- Capture structured response versions, findings, root cause, control weaknesses, corrective actions, recovery recommendations, and requested clarification.
- Associate evidence with a task response and control who may view/download it.
- Identify overdue tasks, approved extensions, escalations, and responsibility for each next action.
- Separate task completion/review from the incident status and formal incident closure.
- Enforce department, employee, incident, field, and purpose access on every API, report, and export.
- Notify the responsible coordinator/responders and EFM when work is assigned, due, returned, submitted, reassigned, or escalated. No notification service was found.
- Report on departmental task performance using approved definitions, without mixing currencies or treating association/task completion as a fraud finding.

## 5. Recommended operating model

### Responsibilities

- **EFM owns the incident record and coordination.** EFM registers/validates the record, decides which bank units need to respond, defines the deliverable and due date, monitors all tasks, consolidates findings, and recommends the next incident action.
- **The department owns its response.** Its designated coordinator receives work, assigns it to an eligible employee, monitors progress, and ensures a response is submitted. A responder documents work and evidence for that assignment only.
- **EFM review remains distinct from departmental submission.** A department response is a submission for EFM review; it does not approve a fraud classification, change the incident status, or close the incident.
- **Closure is an explicit EFM decision.** Completion of all assigned tasks is necessary only if policy says so; it must never automatically close the incident. EFM must record closure basis and authorized decision-maker. Reopening requires its own reason and authority.
- **Clari5 remains outside this workflow.** EFM may record an optional supplied alert/case reference, but does not generate alerts, monitor transactions, or depend on Clari5 availability.

### Example: WEG-GC-006

The existing incident WEG-GC-006 remains the only fraud incident. An authorized EFM coordinator creates two work assignments under it: one for Operations (commission calculation/posting evidence and reconciliation) and one for IT (relevant system configuration/log evidence). Each assignment has a department, coordinator, named responder when known, objective deliverable, priority, due date, visibility scope, and status. The two departments submit independent response versions. EFM reviews each, accepts it or returns it with a reason, and records consolidated findings and next actions on the incident. Neither response creates another incident, and neither response closes the incident.

## 6. Proposed workflows (not approved business policy)

### Incident lifecycle

1. Register and save draft using the existing incident process.
2. Submit for EFM review using the existing submission action.
3. EFM reviews the incident and identifies required departmental contributions.
4. EFM coordinates work assignments; the case remains in the approved investigation status while responses are pending.
5. EFM consolidates findings and either creates additional assignments, records the outcome, or proposes closure/rejection/other permitted status.
6. An authorized independent EFM reviewer/manager makes the closure decision if maker-checker is approved; record rationale and status history.
7. Reopen through a separately authorized transition with reason; previous closure and task history remain intact.

Existing incident statuses are Draft, Submitted, Under Review, Under Investigation, Pending Approval, Closed, Rejected, and Reopened. Do not add or reinterpret statuses until management approves how they align to the new process.

### Department work-item lifecycle

Proposed minimal states: **Assigned → Acknowledged → In Progress → Response Submitted → Accepted/Completed**. EFM may return a response to **Clarification Required**, after which the department submits a new version. A task may become **Cancelled** only with authorized reason. **Overdue** should initially be derived from an active due date and current state, not treated as a manually applied status. Escalation should be an audited event/notification, not a hidden status transition.

Approval is required for the state names, who may transition each state, acknowledgement SLA, response deadlines, extension rules, cancellation, escalation thresholds, business/calendar-day treatment, and whether department coordinator approval is required before EFM receives a response.

## 7. Proposed data and database design

Do not alter existing records, modify migrations 0001–0007, or apply a migration during assessment. A likely forward-only migration set (revision number subject to actual database-head verification) is:

1. **Department reference:** bank-approved code/name, active state, timestamps and audit. Deactivate rather than delete a department already referenced by work.
2. **User-department membership:** user, department, membership/coordination capability, effective dates, and audit actor/reason. A user may belong to multiple departments only if policy permits. This is not the same as branch membership.
3. **Incident work assignment:** FK to existing incident, unique task reference, department, created-by EFM user, department coordinator and/or responder, objective, required deliverable, priority, due date, state, and timestamps. Support multiple assignments per incident and an explicitly designated primary department where appropriate. Do not create duplicate incident records.
4. **Assignment event history:** append-only business events for create, accept, delegate, reassign, due-date change/extension, state change, return, escalation, cancellation, and completion; include actor, timestamp, reason and safe before/after fields.
5. **Versioned response submissions:** work assignment, version, submitting user, findings, structured deliverables, root cause/control weakness/corrective action/recovery recommendation as approved, submitted timestamp, and review/return disposition. Prior submissions must remain readable to authorized reviewers.
6. **Closure decision:** add only if approved closure rules require a separate proposal/approval record beyond existing incident status history. Record closure basis, proposer, approver, reason, time, and linked evidence/work-item dispositions.
7. **Evidence association:** preserve existing `EvidenceMetadata`; add a protected link to a response or assignment only after storage ownership and retention are approved. Do not store files in the frontend public directory or expose raw storage keys.

Use foreign keys with restrictive deletion for referenced departments/users; never cascade-delete historical assignments, responses, evidence, or audit. Add indexes for incident, department, assignee, state, due date, and event/response timelines based on query plans. Database current revision and existing data counts were not inspected. Migration 0007 is only verified as a checked-in script; whether it is applied to the configured database is unknown.

## 8. Role and permission direction

Current roles remain unchanged for this assessment. Proposed roles/actions are subject to EFM, IAM, Information Security, Privacy/Records, HR and Internal Audit approval.

| Proposed role | Proposed responsibility | Initial access boundary |
|---|---|---|
| System Administrator | Accounts, approved reference/department configuration and technical service | No automatic incident findings, task response, victim PII, or evidence-content access |
| EFM Officer / Case Officer | Register incident; prepare and monitor assigned EFM work; document permitted findings | Incident-level access under approved EFM scope; may create assignments only if explicitly granted |
| EFM Supervisor / Coordinator | Triage, create/reassign work, monitor responses, return work for clarification, consolidate | EFM coordination access; may not approve their own work or close their own proposal if maker-checker is required |
| EFM Manager | Management oversight and any formally approved final decision | Aggregated dashboards by default; case-level access/closure authority only as approved |
| Department Coordinator | Receive departmental work and delegate to department employees | Only assignments for authorized department memberships; no unrelated incidents/tasks or broad victim/indicator reveal |
| Department Responder | Investigate and submit response to named assignments | Own assigned work plus minimum incident context; no cross-department task access, EFM status changes, fraud confirmation, or closure |
| Read-Only EFM User | Approved internal oversight | Redacted summaries by default; no task mutation, PII reveal, evidence download, or exports unless approved |
| Independent Auditor (optional) | Independent assurance | Separate read-only role only if Internal Audit approves; audit and redacted samples by default |

Do not create a role per department. Use a small set of job roles plus department membership and assignment-level scope. The existing `EFM Supervisor` and `EFM Manager` should remain distinct if review/coordination and final management authority are separated. Whether Department Coordinator and Department Responder can be held by the same person requires a segregation-of-duties decision. Existing additive multi-role behavior must be reviewed before any new departmental roles are assigned.

Candidate permissions (names are examples, not current catalog entries): `work_item.view_department`, `work_item.view_assigned`, `work_item.create`, `work_item.assign`, `work_item.reassign`, `work_item.respond`, `work_item.submit`, `work_item.review`, `work_item.return`, `work_item.escalate`, `case.closure.propose`, `case.closure.approve`, `case.close`, `case.reopen`, and `department.manage`. Permissions authorize an action; a shared backend policy must also enforce incident, department membership, assignment, field, and status scope. Frontend hiding is not security.

### Proposed action matrix (target design; not current grants)

This matrix describes a direction for management approval. It does not change the five roles currently implemented, grant any permission, or establish a final bank policy. “Scoped” means the backend must verify the user's EFM responsibility, department membership, or assignment on every request.

| Activity | System Administrator | EFM Officer / Case Officer | EFM Supervisor / Coordinator | EFM Manager | Department Coordinator | Department Responder | Read-Only EFM User | Independent Auditor (optional) |
|---|---|---|---|---|---|---|---|---|
| View incidents and tasks | Redacted operational oversight only if approved | Scoped EFM records | Scoped EFM records | Management summaries; case details only as approved | Tasks for own department; minimum incident context | Named assigned tasks; minimum incident context | Redacted view as approved | Read-only, audit scope approved by Internal Audit |
| Register or edit incident | No | Existing approved incident permissions | Existing approved permissions; corrections scoped | No routine editing | No | No | No | No |
| Create or assign departmental work | No | Only if explicitly authorized | EFM coordination; create, assign and reassign within policy | Oversight; no routine assignment | Delegate only within own department if approved | No | No | No |
| Submit departmental response/evidence | No | No impersonation of a department | No impersonation of a department | No | May submit/delegate only if policy says so | Submit for own assignment | No | No |
| Review or return response | No | No self-review; reviewer scope only if approved | Review and return with reason, subject to maker-checker | Escalation/oversight; final review only if approved | Department quality check only if approved | No | Observe evidence and history; no workflow mutation |
| Close or reopen incident | No | No unless separately approved; never own-work self-approval | May recommend/propose; independent authority required if policy says so | Possible final authority only by approved closure policy and segregation control | No | No | No | No |
| View victim PII, full indicators, or evidence content | No automatic access | Need-to-know EFM permission | Need-to-know supervisory permission | Not implied by management role | Denied by default; specific minimum access only if approved | Denied by default | Masked | Denied by default; approved audit sampling only |
| Manage users or reference configuration | Technical/user administration per current approved scope; no case authority | No | No | No, unless separately assigned by policy | No | No | No | No |
| Export operational or sensitive data | No automatic export | Only approved scoped exports | Approved scoped exports | Approved management reports | Department task exports only if approved | Own assignment response only if approved | No by default | Audit extracts only under approved mandate |

The current five-role application has no department coordinator or responder roles, department memberships, or assignment-scoped authorization. These are proposed additions, not present capabilities. If the bank chooses to use existing bank identities, role labels can be implemented as approved permission templates plus department membership rather than creating a separate role for each department. A single person holding both department coordinator and responder responsibilities should not be allowed to self-review a submitted response where maker-checker is required.

### Recommendation rationale and implementation impact

| Recommendation | Problem solved and banking use | Existing support | Required change | Main risk/control |
|---|---|---|---|---|
| Keep one incident as the parent record and attach multiple departmental work items | Operations and IT can independently respond to WEG-GC-006 without creating duplicate incidents | Incident records, statuses and histories exist; departmental task workflow does not | Add department, membership, work-item and event/response persistence with incident foreign keys | Duplicate or orphan work is prevented through foreign keys, unique task references and restrictive deletion |
| Separate EFM coordination from departmental response | EFM requests evidence while Operations/IT remain accountable for their own submissions | Existing EFM roles and notes do not model cross-department ownership or response versions | Add scoped assignment and response APIs/UI and a centralized backend object-scope policy | IDOR and cross-department disclosure; enforce scope on lists, details, exports, dashboards and mutations |
| Version response submissions and preserve reassignment history | A returned response must remain reviewable while the department corrects it; prior employee accountability must remain visible | General audit and incident history exist, but no assignment-level event/version model was found | Add append-only assignment events and response versions; capture actor, time and reason | Sensitive content in audit; store safe summaries and separately protect evidence |
| Make incident closure a separate controlled decision | A department finishing its task must not close the fraud incident | Incident statuses and status history exist; closure authority is not clearly separated from general status updates | Define a closure permission and transition guard; add decision record only if policy requires it | Unapproved workflow policy; management must approve approver, self-approval and prerequisites first |
| Provide minimum-context department access | Departments need enough context to respond but should not browse unrelated incidents or customer PII | Current RBAC is role-based, without department/object scope | Add department membership, assignment scope, field-level rules and negative API tests | Excess access to victims, indicators, evidence or other departments; deny by default |
| Add task queues and departmental performance measures | Managers need outstanding and overdue response visibility | Existing dashboard is incident-focused; no task or departmental metrics | Add indexed due/state queries and reports after definitions are approved | Misleading SLA comparisons; approve calendar, extensions, pause rules and attribution before measuring performance |
| Add controlled notifications and escalation | Responders and EFM need timely awareness of assignments, returns and overdue work | No notification/outbox workflow was found | Add auditable notification events and retry-safe delivery only after channel and escalation policy approval | Duplicate notices or external disclosure; use approved internal channels and least data |
| Protect evidence as a first-class restricted resource | Findings need supporting documents without broadly exposing files | Evidence metadata exists, but a complete upload/download authorization path was not found | Define storage, malware scanning, retention, integrity and per-task authorization before UI delivery | Evidence leakage, malicious uploads and retention breaches; do not expose storage keys or public links |

These recommendations are incremental, but they require a new, forward-only schema revision after design approval and isolated PostgreSQL migration testing. They do not justify modifying migrations 0001–0007, recreating tables, or changing production data during this assessment.

### Segregation and data access

- The assignment maker should not be the only reviewer of the response where independent review is required.
- A responder must not approve their own response or close the incident. Departmental response is not incident closure.
- EFM's case coordinator can request/return information; final closure authority should be separately approved and auditable.
- Department accounts must not see unrelated work by changing a URL or incident/task UUID. Check list, detail, search, exports, dashboard aggregates, evidence downloads, and every mutation at the backend.
- A task should carry the minimum incident context needed. Victim PII, full account/telephone identifiers, sensitive indicators, other department responses, and evidence should remain separately permission-controlled.
- Department membership changes and reassignment must take effect immediately and be audited. Inactive/expired membership must deny task access.
- Do not implement emergency/break-glass reveal until approver, reason, duration, notification, and retrospective review are approved.

## 9. Frontend and backend changes required

**Backend:** department and membership reference APIs; task create/list/detail/update/assign/reassign/respond/review/return/escalate endpoints; centralized object-scope policy; separate task and incident transition validation; response versioning; evidence metadata/upload/download authorization; notification/outbox service if approved; due-date queue queries; audit events; report filters/exports; data-retention and deletion controls.

**Frontend:** EFM incident detail becomes the task coordination center; EFM assignment form; department work inbox; department task details with permitted incident context; response submission and clarification history; reassignment/extension confirmation; EFM review queue; closure proposal/approval; evidence references; department-level dashboards. Unauthorized departments should not see dead links or actions. Preserve existing incident registry and details rather than introducing a parallel case module.

**Testing:** role/action matrix at direct API level; object-scope/IDOR tests; cross-department denial; inactive membership; assignment and reassignment history; multiple parallel tasks for one incident; response versions and return/resubmit; deadline and extension behavior; self-review/self-closure denial; evidence authorization and hash; audit redaction; currency-separated totals; notification retries; migration upgrade on isolated PostgreSQL. Use synthetic users and cases only.

## 10. Management reporting proposal

Only after definitions and scope are approved, add:

- Incident volume and lifecycle distribution from existing approved incident definitions.
- Active assignments by department and incident; unassigned work; due/overdue counts with the bank-approved calendar.
- Response turnaround (assignment to first submission), return rate, age of outstanding tasks, and approved extension counts.
- Incidents with all departmental responses accepted but closure pending; closure/reopen counts and aging.
- Financial loss/recovery and outstanding balance **grouped by original currency**; no cross-currency total.
- Departmental control weakness/corrective-action summaries based on explicitly reviewed structured fields, not automated conclusions.
- Drill-downs only to records the caller may view. Department users must not infer other departments' workload or case facts from global aggregates unless management approves that visibility.

Avoid individual productivity rankings, automatic risk scores, or misleading performance conclusions until HR/EFM approve definitions and context.

## 11. Security, audit and operational gaps

1. No department/assignment authorization exists today. Reuse of `assigned_officer_id` as a substitute would be unsafe.
2. Current `incident.review` lets both Manager and Supervisor use the same status-change/confirmation endpoints. Existing allowed transitions include closure; there is no separate closure permission or mandatory independent approver.
3. EFM edit access is permission-wide rather than owner/assignee-scoped; existing documentation already flags this as a gap.
4. `EvidenceMetadata` has a storage-key field but there is no secure evidence path. A metadata row is not an evidence upload, malware scan, authorization, chain of custody, or retention control.
5. Audit is application-written and not database-enforced append-only. New assignment/response records need their own durable event history; do not claim tamper-proof audit.
6. No notification system, operational escalation policy, SLA engine, holiday calendar, or scheduled overdue job is present.
7. Department response may disclose customer/employee information. Data minimization, field-level access, confidentiality, and legal hold/retention policy must be approved before adding department accounts.
8. Current app user records do not have department membership or bank organizational identity synchronization. User provisioning, transfers, leave, and termination controls need an owner.
9. Deployment readiness remains blocked by existing authentication, key management, audit integrity, backup/restore, monitoring, reverse-proxy/TLS, and security review items already recorded in `DEPLOYMENT_READINESS.md`.

## 12. Risks of transformation

- **Scope expansion:** turning a registry into an operational coordination system increases availability, support, records-retention, notification, and response-time requirements.
- **Overexposure:** departmental users could gain inappropriate visibility into victim PII, financial details, other departments' findings, or evidence.
- **Lifecycle confusion:** conflating incident status with task status could close incidents prematurely or leave cases apparently active after all work is done.
- **Historical integrity:** mapping free-text `reporting_department` or `investigation_status` into new structured fields without approval would fabricate meaning. Do not bulk-convert existing records.
- **Work assignment loss:** reassignment without immutable history obscures accountability and can drop deadlines or responses.
- **Duplicate cases/tasks:** creating separate case rows or one incident per department would fragment history and double-count exposure. Keep one incident and child assignments.
- **Financial reporting:** departmental response amounts must not be added to incident loss or counted multiple times; the incident financial record remains the authoritative exposure unless EFM approves a different model.
- **Workflow bypass:** if departmental users can directly change incident status, confirmation, or close, maker-checker controls are defeated.
- **External-system coupling:** a Clari5 outage or change must not prevent EFM-FIR registration or work coordination.

## 13. Prioritized implementation roadmap

| Priority | Work package | Exit gate |
|---|---|---|
| 0 | Approve operating policy, terminology, department list, role audience, access boundaries, task lifecycle, SLA/escalation, evidence rules, and closure authority | Signed decision log; no unapproved transitions or role grants assumed |
| 1 | Establish department directory and effective user membership; approve how accounts are provisioned and transferred | Synthetic department membership/authorization design passes review; existing users/roles unchanged until mapping approval |
| 2 | Implement assignment/task model and immutable assignment history; API and backend resource checks | PostgreSQL migration succeeds on verified isolated database; allow/deny and reassignment tests pass |
| 3 | Implement department task inbox, delegation, response versioning, review/return and audit | Synthetic multi-department incident workflow passes direct API and browser acceptance |
| 4 | Implement approved evidence handling and notification/deadline escalation | Storage/security, retention, access, retry and operational ownership signed off |
| 5 | Add EFM coordination and manager dashboards/reports with consistent filters and currency separation | Reconciled synthetic aggregates and department-denial tests pass |
| 6 | Closure/reopen controls and production hardening | Independent closure tests, audit integrity, backup/restore, threat review, UAT and deployment approval complete |

Preserve migrations 0001–0007. Any schema work should be forward-only and proposed only after confirming the actual database revision read-only and testing from the supported prior revision on an isolated clone. Do not apply a migration to the configured application database as part of this assessment.

## 14. Decisions requiring management or control-owner approval

1. Is the official term **incident**, **case**, or “fraud case based on incident”? Recommended: retain Incident Registry ID and Incident table as the central case record; avoid a duplicate case number/table.
2. Which exact departments are in scope, who owns the canonical list, and who can create/deactivate values?
3. Is there one primary responsible department per active incident? Can it change, and who approves the change? Can a department have multiple concurrent work items?
4. Who may create, assign, delegate, reassign, extend deadlines, cancel, or escalate tasks? Does EFM assign directly to employees or only to department coordinators?
5. Which employees may access assigned work? What are department membership, temporary coverage, transfers, leave, termination, and immediate revocation rules?
6. What task states, permitted transitions, acknowledgement targets, response deadlines, business-day/holiday rules, extensions, and overdue/escalation thresholds apply?
7. What constitutes an adequate departmental response? Which fields are mandatory (findings, evidence, root cause, control weakness, corrective action, recovery recommendation)?
8. Who reviews a response within the department and who accepts/returns it within EFM? Can a coordinator review their own response?
9. What incident information does each department see? Approve specific access to victim identity, account/telephone indicators, financial amounts, narratives, evidence, and other departments' responses.
10. Who can propose closure, who makes the final closure decision, what prerequisites apply, and is dual approval required? Which reasons/evidence must be retained? Who can reopen?
11. Where do evidence files reside; what file types/limits, malware scanning, hash/signature validation, access logging, legal hold, retention, destruction, and export controls apply?
12. Which events trigger in-app/email/other notification? Are external mail systems approved for confidential case metadata? Who owns failed notification retries?
13. What management metrics are approved? Define overdue, turnaround, return rate, completion, loss attribution, repeat control weakness, and denominator before publication.
14. Is independent Auditor/Compliance application access required? Define read-only scope separately from technical administration.
15. Are multiple roles allowed for the same person? How will self-assignment, self-review, temporary staffing, and segregation of duties be controlled in small departments?
16. What is the records retention schedule and relationship to existing EFM, legal, HR, and evidence systems? Is any further system integration approved? Clari5 integration remains out of scope unless separately requested.

## 15. Assessment verification boundary

- This assessment used repository source and documentation only. No database query, migration, role change, test run, production operation, or record update was performed.
- Checked-in migration scripts run through `0007`; configured database current revision was not checked.
- The document distinguishes verified source capabilities from proposed designs. Existing automated test names indicate incident/auth/RBAC/dashboard/report/import coverage; they do not demonstrate the new departmental workflow because no such endpoints/pages exist.
- Production readiness and browser UAT are not established by this assessment. See `DEPLOYMENT_READINESS.md` and `UAT_TEST_PLAN.md` for existing verification gaps.
