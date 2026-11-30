# Persistent Departmental Coordination — Operator and Technical Notes

## Purpose

Departmental Requests records follow-up work linked to an existing EFM-FIR incident. It is a separate workflow from incident registration and incident confirmation. A request or response does not prove fraud and does not change the linked incident's status.

## User workflow

Open an incident and choose its **Departmental Requests** section to review or create requests in that incident's context. The existing request queue remains available through the contextual **Open request queue** link. Create a request by selecting an active receiving department, entering the subject and request description, choosing priority, and optionally setting a due date. An incident-linked request is assigned to the department; assignment to an individual is optional and limited to current active department members.

The receiving assignee or a current department member starts work and submits a response. An authorized independent reviewer accepts the response or asks for clarification. Clarification returns the item to the department for a further response. After acceptance, an independent reviewer can close the request with a reason. A manager or supervisor with close permission may reopen it with a reason. Assignment changes, responses, reviews, status changes, and escalation-draft preparation are retained in request history and the application audit trail.

An escalation action prepares a draft only. EFM-FIR does not send email or other external communications from this workflow.

## Authorization model

Every API endpoint checks its specific permission. Request visibility also has server-side scope: users with `coordination.request.view_all` can see all requests; otherwise a user can see a request they created or one assigned to their current department membership. Directly assigned employee access is also limited to current department membership. All request access additionally requires `incident.view`.

| Existing role | Coordination permissions introduced by revision 0011 |
| --- | --- |
| EFM Manager | Scoped permission set plus view all, assign, review, close |
| EFM Supervisor | View all, create, assign, respond, review, close |
| EFM Officer | Scoped view, create, respond |
| Read-Only EFM User | None |
| System Administrator | None by default |

These grants are narrow implementation defaults, not a record of stakeholder approval. Department memberships do not grant roles or permissions. Do not grant System Administrator, or any other role, additional coordination access without approval and a reviewed permission update. The separate top-level sidebar destination was removed; the incident page owns the contextual request experience, while the same queue/actions component serves the linked queue route.

## Persistence and integrity

Revision `0011` creates five related tables: `coordination_requests`, `coordination_assignments`, `coordination_responses`, `coordination_reviews`, and `coordination_events`. Foreign keys preserve links to incidents, departments, users, assignments, and responses. A partial unique index ensures one current assignment per request. Assignment, response, review, and event records are retained; reassignment does not replace old history. Revision `0012` adds incident-scoped filtering to the existing queue API; no new coordination data model is introduced by that filter. The revisions are forward-only to preserve operational records.

No migration has been applied as part of this work. The revision was rendered as offline SQL only. Apply it only through the repository's approved migration and backup procedure after reviewing the target database and receiving change authorization.

## Not implemented

- Attachments on departmental requests.
- Automatic reminders, escalations, or external communications.
- Persistent coordination analytics/dashboard metrics.
- Department and membership master data seeding.
- PostgreSQL integration or authenticated browser acceptance in this increment.

The separate EFM Intelligence synthetic coordination demonstration remains process-local and resets when its backend process restarts. It is not the persistent workflow documented here.
