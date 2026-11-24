# EFM-FIR Case Coordination Requirements Workshop

**Purpose:** Meeting worksheet for EFM business owners, participating departments, IT, Information Security, IAM, Records Management, and Internal Audit. Use it to agree what the bank needs before development begins.

**Status:** Requirements discovery aid. It is not approved policy, a permission change, or an implementation specification. The current application remains an incident registry; department assignments, automated routing, and overdue escalation are not implemented as complete workflows.

## 1. The business outcome to agree

EFM-FIR should retain one authoritative incident record and give authorized departments a controlled way to respond to work linked to that record. EFM coordinates the work, departments remain accountable for their responses, and an authorized EFM role decides what happens to the incident. A task response must not create another incident or close the incident automatically.

The intended benefit is traceable coordination and historical records. Clari5 continues to generate alerts and monitor fraud; EFM-FIR may record a supplied Clari5 reference but must operate if Clari5 is unavailable.

## 2. Recommended scope and priorities

### Minimum useful release

1. Keep the existing incident registration and incident record as the single source for incident classification, financial impact, victims, entities, indicators, and incident status.
2. Configure an approved department directory and connect authorized bank users to one or more departments.
3. Let EFM create one or more assignments under an incident with department, requested action, expected deliverable, priority, due date, and responsible department coordinator.
4. Let a department coordinator assign or reassign a named responder within their department, preserving who held the work and when.
5. Let the responder save and submit a dated response. Let EFM accept it or return it with a reason; retain prior submissions.
6. Show EFM and department users their authorized work queues, due dates, task history, and clear status labels.
7. Derive overdue state from due date and task state. Send an auditable notification/escalation according to an approved rule. Escalation must not silently change incident status, confirm fraud, or close an incident.
8. Keep victim PII, full identifiers, evidence, other departments’ responses, and incident actions restricted independently from basic task access.
9. Keep formal incident closure as a separate, explicitly authorized action with recorded rationale and decision-maker.

### Later, only if justified

- Automated selection of an individual employee based on capacity, skill, branch, or availability.
- Integration with bank identity/HR directory, email, document management, or notification services.
- Department performance comparisons and SLA analytics.
- Advanced evidence workflows or structured corrective-action tracking.

Avoid adding these before ownership, data quality, access, and operational support are agreed. A rules-based department routing pilot is simpler and more explainable than algorithmic employee allocation.

## 3. Assignment and overdue escalation decisions

### Assignment: distinguish the two meanings

| Option | Meaning | Benefits | Risks / prerequisites | Recommendation for initial release |
|---|---|---|---|---|
| Department routing | Approved incident attributes or an EFM user's selection suggest/choose the responsible department | Work reaches the right unit consistently; rule can be explained and reviewed | Requires approved routing rules, ownership, exception handling, and rule-change audit | Start with EFM selecting from an approved searchable department list; optionally show a recommendation only after approved rules exist |
| Named employee allocation | System chooses the individual responder | Can reduce coordinator effort | Requires reliable membership, role, workload, leave, skills, fairness, conflict and transfer data; opaque or stale inputs misroute sensitive work | Do not auto-select individuals in the minimum release; department coordinator assigns the responder |

If management requires automatic department routing, agree its behavior before implementation:

- Which approved inputs can route work (fraud type/category, branch, channel, or another controlled value)? Which are prohibited?
- Is the rule a suggestion requiring confirmation or an automatic assignment?
- Who owns each rule and approves changes? How are rule version and routing reason recorded?
- What happens when no rule matches, multiple rules match, the department is inactive, or staff membership is missing?
- Can EFM override the result? Who can reassign, and what reason is mandatory?
- Is there one primary responsible department, and who can change it? Can supporting departments work in parallel?

**Practical default to discuss:** EFM confirms the department (system may suggest only from approved rules); department coordinator assigns a named employee. This keeps operational accountability visible while bank organization and staffing data mature.

### Expired due dates: proposed behavior

An overdue task should be a derived condition: the due date has passed under the approved calendar and the task is not in an approved terminal state or pause state. A scheduled process may detect that condition and create an escalation event/notification. It should not automatically reassign, alter the incident's status, mark a response complete, or expose the case to a wider audience without policy approval.

Decisions to record:

1. **Clock:** calendar days or working days? Which time zone, business calendar, holidays, and end-of-day cutoff apply?
2. **Start/pause:** does the clock start at assignment or acknowledgement? Does a clarification return, approved extension, or dependency pause it?
3. **Threshold:** escalate immediately at expiry, after a grace period, or through staged thresholds (for example, coordinator then department head then EFM management)? Avoid setting numerical thresholds in code until the business owner approves them.
4. **Recipients:** who sees the original task and each escalation? Is the responder's department head always included? Are confidential incident details minimized in notifications?
5. **Repeat behavior:** one event per threshold or recurring reminders? Prevent duplicate notifications when the scheduler retries.
6. **Override:** who can extend a due date, what reason is needed, and is approval required? Preserve the old and new dates and actor.
7. **Ownership:** who monitors failed notifications and the scheduler? What is the manual fallback during service outages?
8. **Meaning:** escalation flags a missed response deadline; it does not establish misconduct, negligence, or fraud.

**Recommended initial control:** derive overdue state in the queue/report, create an idempotent audited escalation event at approved thresholds, notify only approved recipients, and keep a human responsible for follow-up. Do not auto-close, auto-reassign, or score staff.

## 4. Role design: define responsibilities first

Roles should be derived from distinct business authority and risk, not from a feature list or every department title. A feature describes what the service does; a role states who is accountable and which actions they may perform. Backend permissions then enforce those actions, while department membership and assignment scope limit which records they apply to.

| Responsibility | Minimum practical role concept | Why it exists | Key boundary |
|---|---|---|---|
| Register and maintain the central fraud incident; coordinate departmental requests | EFM Case Officer / Coordinator (may map to an existing EFM Officer/Supervisor permission template after approval) | One accountable owner for incident quality and cross-department coordination | Cannot approve their own work where maker-checker applies; access remains need-to-know |
| Review EFM work and responses; return incomplete work; oversee queue | EFM Reviewer / Supervisor | Independent quality control and operational supervision | Review authority must be distinct from task submission; no assumed final closure authority |
| Approve closure and oversee exposure/workload | EFM Manager or separately authorized closure approver | Management accountability for material decisions and institutional oversight | Management role does not automatically imply full PII/evidence access; must not approve own work |
| Receive/delegate work within a department | Department Coordinator | Department head/delegate ensures work is assigned and answered | Department scope only; no broad incident browsing or unrelated departmental work |
| Perform assigned work and submit response | Department Responder | Named accountability for the response | Own assigned tasks only; cannot approve own response or close the incident |
| Maintain accounts and technical configuration | System Administrator | Availability and access provisioning | Technical administration does not confer fraud findings, victim PII, evidence, or closure rights |
| Read-only management or independent assurance | Read-Only EFM / optional Auditor, if a real audience and mandate exist | Allows necessary oversight without edit authority | Redacted/minimum data; Auditor requires Internal Audit ownership and independence |

The bank should decide whether coordinator and responder are separate role templates or scoped capabilities that one employee can hold. Even if one person performs both due to staffing, the same person must not perform a required independent review of their own response. Do not replace the current five roles or grant departmental access until the role mapping and transition plan are approved.

## 5. Role and action questions for the meeting

For each action, name the accountable role, permitted scope, required reason, and independent checker where needed.

| Action | Questions to resolve |
|---|---|
| Register/save draft/submit incident | Who can create? Who owns corrections after submission? Can creator edit while review is pending? |
| Create departmental task | Which EFM role may request work? Is a task allowed before incident submission/review? |
| Assign/reassign employee | Does EFM assign departments only, or also individuals? Can coordinators delegate? What reasons/history are required? |
| Respond/attach evidence | Which bank users can respond? What fields/documents may they provide? Who may see another department's response? |
| Review/return response | Which EFM role accepts or returns? Is department-level checking required first? Is the task creator permitted to review? |
| Extend/escalate | Who grants extension? Who receives escalation? What calendar and thresholds apply? |
| Confirm/reverse fraud classification | Which existing approved review authority applies? What evidence and reason are required? Keep separate from task completion. |
| Close/reopen incident | Who proposes, who approves, can the maker approve, and what outstanding tasks/evidence must be addressed? |
| View customer data/evidence | What is the minimum context per task? Which roles need unmasked fields and for what documented purpose? |
| Export/report | Can departmental users export? Which fields are redacted? Are downloads audited and retained? |

## 6. Integration needs and boundaries

Integrations should reduce duplicate identity and notification work without making incident coordination dependent on an external system.

| Candidate integration | Business value | Needed bank owner / decisions | Safe initial boundary |
|---|---|---|---|
| Bank identity provider / directory (for example, approved Active Directory or SSO) | Central login, timely disablement, user identity | IAM: supported protocol, MFA, group ownership, joiner/mover/leaver process, service account policy | Keep current authentication until approved; do not infer department permissions from unreviewed groups |
| HR or organizational directory | Current department, manager and employment status | HR/IAM: authoritative source, sync frequency, effective dates, transfer/termination behavior | No dependency for pilot if controlled membership can be administered and audited manually |
| Internal email or approved notification service | Assignment, due date, response, return and escalation notices | IT operations/security: supported service, recipient rules, delivery and retry ownership | Notify minimal metadata; link back to authenticated application; no sensitive evidence in email |
| Document management / approved secure file store | Controlled evidence storage and retention | Records/IT/security: classification, malware scanning, size/type limits, retention/legal hold, recovery, access logging | Do not treat metadata alone as secure file handling; defer file uploads until controls exist |
| Clari5 | Context reference may help staff correlate records | No integration requested; owner approval would be required for any future interface | Manual optional EFM Alert ID only; no monitoring, alert creation, or runtime dependency |
| Branch/reference source | Consistent incident routing or reporting if business uses it | Reference-data owner: authoritative values and update process | Branch and department remain different concepts; do not infer department from branch absent approved rule |

## 7. Usability and access requirements

Ask officers, coordinators, responders and managers to walk through their real daily work, not just review screen mockups.

- EFM can create an assignment from the incident detail page without re-entering incident facts.
- Department users land on **My Department Work** or **My Assigned Work**, not a global incident registry.
- Each task page states the incident reference, task owner, requested deliverable, due date, status, permitted actions and why the user can access it.
- Incident status and task status are shown separately with plain-language definitions.
- Returned work displays the reviewer’s reason and the prior submission; submitting a correction creates a new version.
- Overdue tasks and escalations display due date, elapsed time, threshold/event and next accountable role; no punitive wording.
- Empty, loading, permission-denied and service-error states are distinct. Do not show inaccessible records as if no records exist.
- Notifications link to the authorized task and never contain full customer identifiers or sensitive evidence.
- Users can see the history of assignment, reassignment, due-date changes, submission, return, escalation and closure decision with actor and timestamp.
- Keep search and reports scoped to the caller; do not leak record existence through counts or autocomplete.

## 8. Data, controls, and minimum technical expectations

These are baseline acceptance expectations, not a certification claim:

- Preserve the existing incident IDs, records, financial values, import provenance and audit history.
- Add any future schema only in a forward migration, after approval and successful isolated PostgreSQL upgrade/rollback review. Never reset production or edit migrations 0001–0007.
- Keep tasks as children of incidents with stable references, restrictive foreign keys, indexed queues, and immutable reassignment/response history.
- Enforce default-deny role, department, assignment, field, and status checks on every API, export, download and aggregate—not only in the frontend.
- Separate incident status, task status, response review, fraud confirmation, and closure decision.
- Require reason/actor/time for reassignment, due-date extension, response return, escalation override, and closure actions as approved.
- Use exact decimal arithmetic and keep every financial amount grouped by its original currency. Department responses must not duplicate incident financial totals.
- Protect PII, evidence, credentials, and identifiers; redact logs and notifications; use synthetic data for acceptance tests.
- Use idempotent scheduling/notification so a retry cannot duplicate escalation events or work assignments.
- Provide operational ownership for scheduler health, failed notifications, backups, restore tests, audit review, and account revocation.

## 9. Meeting decision record

Complete during or immediately after the meeting. Record a named business owner and approval date for each decision. “Discussed” is not the same as approved.

| Decision | Proposed owner | Meeting outcome / exact rule | Approved by / date | Follow-up |
|---|---|---|---|---|
| Official term: incident, case, or case based on incident | EFM management |  |  |  |
| Pilot departments and department directory owner | EFM + HR/IAM |  |  |  |
| Department routing: manual, suggested, or automatic; routing criteria | EFM business owner |  |  |  |
| Named employee allocation and coordinator authority | Participating department heads |  |  |  |
| Task fields, priority definitions and allowed task states | EFM + departments |  |  |  |
| Business-day calendar, due-date start/pause and extensions | EFM + department heads |  |  |  |
| Escalation thresholds, recipients, repetition and outage fallback | EFM management + IT operations |  |  |  |
| Department response review and clarification authority | EFM + department heads |  |  |  |
| Incident closure/reopen authority and maker-checker | EFM management + Risk/Compliance |  |  |  |
| Department access to incident context, victims, indicators and evidence | Information Security + Privacy + EFM |  |  |  |
| User source, department membership, transfers and immediate revocation | IAM + HR |  |  |  |
| Evidence storage, retention, legal hold and recovery | Records + IT Security |  |  |  |
| Notification channel and confidential content rules | IT operations + Information Security |  |  |  |
| Management reporting definitions and SLA interpretation | EFM management |  |  |  |
| Pilot success measures, UAT participants and go/no-go owner | EFM sponsor |  |  |  |

## 10. Suggested meeting flow (60–90 minutes)

1. **5 min — Purpose and boundary:** registry and coordination platform; Clari5 remains detection/alert platform.
2. **10 min — Walk through one real, sanitized example:** WEG-GC-006, Operations plus IT, parallel responses, EFM consolidation, authorized closure.
3. **15 min — Agree minimum release:** validate section 2; explicitly defer lower-value integrations and advanced metrics.
4. **15 min — Assignment and escalation:** decide who routes department work, who selects employees, business calendar, threshold, recipients, override and operational owner.
5. **15 min — Roles, access and closure:** assign authority for each action in section 5; address self-review, PII, evidence and cross-department access.
6. **10 min — Data and integration owners:** confirm IAM/HR source, notification channel, evidence retention, reference ownership.
7. **5–20 min — Record decisions and actions:** name approvers, due dates, unresolved questions, pilot departments and acceptance owner. Do not translate unresolved topics into code defaults.

## 11. Suggested pilot acceptance scenarios

Use synthetic records and accounts. These validate requirements after implementation; they are not claims about current functionality.

1. EFM creates one incident and two assignments for Operations and IT; both point to the same Incident Registry ID.
2. A coordinator sees only their department work and delegates within the approved membership; an unrelated department user is denied through direct API requests.
3. Two responders submit independent responses and permitted evidence; each version preserves author, time and earlier versions.
4. EFM returns one response with a reason; the department submits a correction; the previous response remains visible to authorized users.
5. A task passes its approved due threshold; exactly one escalation event is recorded and the correct roles are notified; the incident itself remains in its prior status.
6. A due-date extension changes the active deadline while retaining the original date, actor and reason; the escalation clock follows the approved rule.
7. A responder cannot review their own submission, change fraud confirmation, close the incident, view another department’s assignment, or reveal restricted victim data.
8. Department task completion does not close the incident. An authorized independent EFM decision closes or returns it with a recorded rationale.
9. Management sees approved aggregate task and financial reports; loss and recovery remain separated by currency and drill-down obeys record permissions.
10. User transfer/deactivation removes old department access immediately; assignment history remains intact.

## 12. Recommended next step after the meeting

Convert approved decisions into a signed workflow/permission specification and a small pilot backlog. Resolve data owners, department memberships, access boundaries, due-date/escalation policy, evidence controls, and closure authority before schema design. Then implement in increments: department membership and scoped task assignment; response and review history; overdue queue and approved notifications; finally management reporting and closure controls. For every increment, test allowed and denied API actions on an isolated PostgreSQL database and preserve all existing incidents and roles until an approved migration plan is ready.

The current source assessment and implementation gaps are documented in `CASE_MANAGEMENT_TRANSFORMATION_ASSESSMENT.md`.
