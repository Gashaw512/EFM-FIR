# Persistent Departmental Coordination — Operator and Technical Notes

## Purpose

Departmental Requests records follow-up work linked to an existing EFM-FIR incident. It is a separate workflow from incident registration and incident confirmation. A request or response does not prove fraud and does not change the linked incident's status.

## User workflow

Open an incident and choose its **Departmental Requests** section to review or create requests in that incident's context. The existing request queue remains available through the contextual **Open request queue** link. Create a request by selecting an active receiving department, entering the subject and request description, choosing priority, and optionally setting a due date. An incident-linked request is assigned to the department; assignment to an individual is optional and limited to current active department members.

The receiving assignee or a current department member starts work and submits a response. An authorized independent reviewer accepts the response or asks for clarification. Clarification returns the item to the department for a further response. After acceptance, an independent reviewer can close the request with a reason. A manager or supervisor with close permission may reopen it with a reason. Assignment changes, responses, reviews, status changes, and escalation-draft preparation are retained in request history and the application audit trail.

An escalation action prepares a draft only. EFM-FIR does not send email or other external communications from this workflow.

## Authorization model

Every API endpoint checks its specific permission. EFM Users with `coordination.request.view_all` can see all requests; other EFM Users see requests they created or those in their authorized scope. Department Users are always restricted in the service layer to current requests assigned to an active department in which they have effective membership; a `view_all` grant cannot bypass this boundary. Department Users do not need or receive `incident.view`, cannot use incident routes, and receive a minimized request projection without an incident database ID or requester identity. They can see only the request context needed to respond. Current department membership is checked again before work starts or a response is submitted.

| Role/category | Coordination access |
| --- | --- |
| EFM Manager | View all, assign, review, close, as configured by its existing template |
| EFM Supervisor | View all, create, assign, respond, review, close, as configured by its existing template |
| EFM Officer | Scoped view, create, respond, as configured by its existing template |
| Read-Only EFM User | No coordination permission by default |
| System Administrator | No coordination permission by default |
| Department User | Database-backed Department role; only request view/respond permissions, plus active department membership |

These grants are implementation defaults, not a record of stakeholder approval. Department membership alone grants no application permission. A Department User cannot create or reassign requests, review responses, close requests, read incident records, or access sensitive customer/entity/indicator information. A Department User queue is scoped in the backend even if a permission row is misconfigured. An EFM User may manually route a request to any active department, whether or not a Fraud Type ownership mapping exists or lists that department. The selected department and its active membership determine request visibility; an individually assigned officer must be an active member of that department. Fraud Type ownership remains separate configuration for future automatic routing and escalation and does not automatically assign a request. No request automatically changes incident ownership, status, or confirmation. The incident page owns the contextual request experience, while the same queue/actions component serves the linked queue route.

## Persistence and integrity

Revision `0011` creates five related tables: `coordination_requests`, `coordination_assignments`, `coordination_responses`, `coordination_reviews`, and `coordination_events`. Foreign keys preserve links to incidents, departments, users, assignments, and responses. A partial unique index ensures one current assignment per request. Assignment, response, review, and event records are retained; reassignment does not replace old history. Revision `0012` adds incident-scoped filtering to the existing queue API; no new coordination data model is introduced by that filter. Revisions are forward-only to preserve operational records.

Revision `0013` adds role categories and configurable-role metadata, preserving existing role links and permission mappings and seeding a minimal Department Request Participant template. This continuation adds source-only revision `0014` for request/response attachment links and a withdrawn coordination status. It is forward-only and was not applied. The existing department, request, and evidence records were not connected to during this implementation. Verify deployed migration state independently; apply revisions only through the approved migration and backup procedure after target confirmation and change authorization.

## Not implemented

- Automated reminders, escalations, or external communications.
- Persistent coordination analytics/dashboard metrics.
- Department and membership master data seeding.
- PostgreSQL integration or authenticated browser acceptance in this increment.

## Request attachments and reversible actions (source implementation)

Revision `0014` adds explicit request/response-scoped links to the existing private `EvidenceObject` store. The response/request composite foreign key prevents an attachment from naming a response belonging to another request. Uploads reuse filename/content-signature validation, file-size limits, private quarantine storage, SHA-256 integrity checks, the approved scanner setting, and clean-only download behavior. When no scanner is configured, files remain quarantined as `awaiting_scan`. Request/response creation is independent of upload success; the user can retry a failed upload. Attachment links can be withdrawn with a reason while retaining evidence metadata and the audit trail.

Request edits and withdrawals append before/after amendment or withdrawal events. Submitted responses remain immutable; clarification requests allow a subsequent response sequence instead of silently replacing a response. Department Users see only request-level documents and response attachments for the active assignment; requesters remain redacted, and they cannot retrieve incident details through this workflow. Authorization and scanning behavior have source-level/unit coverage only at this stage. No migration was applied and no PostgreSQL or browser acceptance was performed.

The separate EFM Intelligence synthetic coordination demonstration remains process-local and resets when its backend process restarts. It is not the persistent workflow documented here.

## Current routing and operational summary behavior (Increment 15)

Fraud Type ownership is a recommendation for the current effective date and supports future approved automatic routing/escalation; it is not a creation prerequisite. When no effective mapping exists, an EFM user with request-creation authority may select an active receiving department. If a valid map exists and a different department is selected, or legacy mappings conflict, the existing request-assignment permission and a reason are required. The department is not assigned automatically, and no employee is assigned automatically.

Department Users see only requests currently assigned to an active department in which they have active membership. This does not grant visibility to every incident of that fraud type. Request workload summary is exposed through the existing Dashboard and coordination CSV through Reports & Analytics; both apply request visibility scope. The existing request queue also accepts a user-selected outstanding "due through" date to identify approaching deadlines without an invented threshold. Metrics distinguish requests from linked incidents, use manually recorded due dates for overdue status, and report observed calendar-day turnaround only. There are no invented SLA values or automatic escalations.

See `../INCREMENT_15_IMPLEMENTATION_STATUS.md` for current test results and approval boundaries. The source does not prove PostgreSQL/UAT behavior, configured scanner availability, or database-enforced audit immutability.
