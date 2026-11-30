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

These grants are implementation defaults, not a record of stakeholder approval. Department membership alone grants no application permission. A Department User cannot create or reassign requests, review responses, close requests, read incident records, or access sensitive customer/entity/indicator information. A Department User queue is scoped in the backend even if a permission row is misconfigured. EFM request creation requires an incident with a Fraud Type and permits only its effective primary or configured supporting department; conflicting or missing ownership blocks creation with an actionable message. An explicitly selected supporting department is treated as involved for that request. No request automatically changes incident ownership, status, or confirmation. The incident page owns the contextual request experience, while the same queue/actions component serves the linked queue route.

## Persistence and integrity

Revision `0011` creates five related tables: `coordination_requests`, `coordination_assignments`, `coordination_responses`, `coordination_reviews`, and `coordination_events`. Foreign keys preserve links to incidents, departments, users, assignments, and responses. A partial unique index ensures one current assignment per request. Assignment, response, review, and event records are retained; reassignment does not replace old history. Revision `0012` adds incident-scoped filtering to the existing queue API; no new coordination data model is introduced by that filter. The revisions are forward-only to preserve operational records.

This access-model increment adds forward-only revision `0013` for role categories and configurable-role metadata, preserving existing role links and permission mappings and seeding a minimal Department Request Participant template. No migration was applied and no database was connected to during this work. Verify deployed migration state independently; apply revisions only through the repository's approved migration and backup procedure after target confirmation and change authorization.

## Not implemented

- Attachments on departmental requests.
- Automatic reminders, escalations, or external communications.
- Persistent coordination analytics/dashboard metrics.
- Department and membership master data seeding.
- PostgreSQL integration or authenticated browser acceptance in this increment.

The separate EFM Intelligence synthetic coordination demonstration remains process-local and resets when its backend process restarts. It is not the persistent workflow documented here.
