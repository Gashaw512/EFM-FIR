# Coordination Persistence Design

**Status:** Proposed design only. No migration prepared or applied. The existing demonstration remains process-local and available as a synthetic fallback.

## Current model and gap

The demonstration stores requests in a Python process list. It supports a synthetic incident reference, receiving department, subject/description, due date, priority, status, response, event history, reassignment and a human-reviewed escalation draft. It resets on backend restart, is not consistent across multiple workers, and has no real department directory, employee assignment, document storage or durable audit history. It must not be used as operational case management.

Existing `Incident`, `AppUser`, `AuditLog`, `EvidenceMetadata` and incident-status-history records provide reusable concepts, but their current semantics must be preserved. In particular, incident status history is not ticket history. Existing evidence metadata is incident-scoped and must not be repurposed without checking ownership and authorization semantics.

## Proposed entities

All entities below are conceptual pending business, records-owner, security and architecture approval.

| Entity | Purpose and principal fields |
|---|---|
| `CoordinationRequest` | Stable request reference; required parent `incident_id` FK with `ON DELETE RESTRICT`; subject, request description, priority, current ticket status, due date; requester and created/updated timestamps. Ticket status is independent of incident status. |
| `CoordinationAssignment` | Versioned assignment history: request FK, department FK, optional assigned employee FK, assigned-by user, assignment start/end, due date, reason. Preserve old assignments; enforce one active assignment per request using a database-supported invariant. |
| `CoordinationResponse` | Request and assignment FK, response author/time, response text or protected document metadata, submission sequence, and superseded/clarification linkage. Do not overwrite earlier submissions. |
| `CoordinationEvent` | Append-oriented lifecycle history: actor, event, prior/new status, reason, timestamp, correlation reference. Restrict updates/deletes through application authorization and database grants; define retention with records owners. |
| `CoordinationReview` | Response FK, reviewer, decision (accept/clarify), reason, timestamp. Enforce maker-checker in the service and test it; database constraints alone cannot express authenticated user separation reliably. Closure is a separate authorized event and never closes the incident automatically. |

Department and department-membership references are an additional prerequisite because current user records do not model organizational assignment. Add them only after HR/identity source, ownership, hierarchy and data stewardship are approved. File content should use an approved protected evidence store; the database should hold metadata and access references, not arbitrary unscanned uploads.

## Workflow and integrity

Proposed lifecycle: Draft → Submitted → Assigned → In Progress → Response Submitted → Reviewed → Closed. Clarification Requested and Reopened are controlled transitions. Reassignment creates a new assignment version and event; it never erases the prior responsible department or employee. Due-date changes record actor and reason. Overdue is a derived condition; escalation should create a reviewed event/draft and must not silently reassign or close a request. A response, request closure, or escalation must not alter confirmed fraud status.

Requests must reference existing incidents; they must not create duplicate incidents. A soft-retained request record should not be hard-deleted where it has assignments, responses or events. Define archival and retention periods with the Bank's records schedule, legal hold and privacy policy before implementation.

## Authorization and audit

Existing five roles and permissions remain unchanged. Current permission reuse in the prototype is not a production policy. A production design needs approved dedicated actions for request create/view/assign/respond/reassign/review/close/escalate and department-scoped record visibility. Require server-side checks on every operation. Deny access by default; validate both request authorization and parent-incident visibility. Prevent a requester from reviewing/closing their own request. Log actor, action, request reference, decision and timestamp without copying sensitive response bodies into audit logs. Require separate audit read access and protect audit records from routine modification.

The current prototype keeps creator identity internally to enforce maker-checker, removes internal actor IDs from API representations, and blocks creator review, clarification return and closure. This in-memory control is a demonstration safeguard, not a durable authorization guarantee.

## Migration and rollout strategy

1. Obtain management approval for workflow, department ownership, SLA/due-date meaning, priority definitions, closure authority, escalation, and retention.
2. Obtain Security/IAM approval for department membership, dedicated permissions, sensitive-data rules and audit requirements.
3. Define migration requirements in a new forward-only Alembic revision; do not edit applied revisions or alter current incident records. Parent FK must use restrictive deletion semantics.
4. Test upgrade and model/schema consistency on a verified isolated PostgreSQL version matching deployment. No downgrade-based rollback; use a reviewed forward corrective revision if needed.
5. Run a synthetic pilot with durable history, concurrency, duplicate/idempotency, authorization, backup/restore and retention tests.
6. Keep the synthetic process-local demo behind an explicit demo configuration until the persistent workflow is accepted and verified. Do not dual-write real requests to both stores.

No schema requirement is approved by this design and no migration is authorized.
