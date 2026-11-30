# Departments and Fraud Scenarios — Operator Guide

This feature adds configurable department and fraud-scenario references to EFM-FIR. It reuses the existing fraud category/subtype catalogue and application users. It does not create departments or scenarios automatically, change an incident's status, or assign a department based on an unconfigured mapping.

## Access

The current code grants these narrowly scoped permissions to the **System Administrator** role only:

- `department.manage` — create, edit, activate and deactivate departments.
- `department.membership.manage` — associate existing active EFM-FIR users with one or more departments and end dated memberships.
- `fraud_scenario.manage` — create and maintain scenario definitions linked to existing fraud categories and optional subtypes.
- `fraud_scenario.ownership.manage` — assign one primary and optional supporting departments with effective dates and review ownership history.

No department names, staff memberships, scenarios, or ownership mappings are seeded. Department membership is organizational information and does not grant application roles or permissions.

## Configure departments

1. Open **Departments & fraud scenarios** from the administration navigation.
2. Choose **Departments & membership**, then **Add department**.
3. Enter an approved code, name, effective start date, and optional description/end date.
4. Select a department to review its membership list. Add an existing active application user with an effective date and reason, or end an existing membership with a reason.
5. Use **History** to review membership changes. Memberships are retained; ending one does not delete the record.

Users may have memberships in multiple departments. Existing application role permissions continue to govern what each user can do.

## Configure scenarios and ownership

1. Choose **Fraud scenarios & ownership**, then **Add scenario**.
2. Enter a unique code and name, select an existing fraud category, and optionally select a subtype belonging to that category.
3. Set the effective window and optional description/handling guidance. No existing incident is automatically converted into a scenario.
4. Select the scenario to configure ownership. Choose one primary department, optional supporting departments, an effective date, and a reason.
5. Review the dated ownership history before making a later change. A change creates a new version and preserves the prior assignment.

Departments must be active and effective on the ownership start date. A department cannot be both primary and supporting in the same assignment.

## Incident registration and details

After a fraud category and optional subtype are selected, incident registration loads matching active scenarios. If at least one matching scenario is configured, the officer must select one; no scenario is selected automatically. If there are none, the incident can still be registered for an unconfigured category/subtype. The backend repeats this validation.

Incident Details shows the selected scenario and the primary/supporting department mapping that was effective on the incident date. Existing incidents remain valid with no scenario and show **Not configured** or **Not assigned** where appropriate. Updating a scenario's ownership does not reassign existing incidents or change their status.

## Data and deployment notes

- The schema is introduced by forward-only Alembic revision `0010` after `0009`.
- The migration was rendered and inspected offline; it has **not** been applied to any database as part of this work.
- Do not populate real departments, memberships, scenario definitions, or ownership until the bank's approved values are available.
- Department/scenario administrative changes and membership/ownership changes are recorded in the existing audit trail. Membership and ownership histories are separately viewable to the corresponding authorized administrator.

## Departmental coordination requests

Persistent, incident-linked coordination requests are available from **Departmental Requests** for users who already have `incident.view` plus the applicable coordination permission. The feature is separate from incident status and does not confirm fraud, close an incident, or send messages outside EFM-FIR.

1. An authorized officer or supervisor creates a request against an existing incident, selects an active receiving department, and enters a subject, request, priority, and optional due date.
2. The request is assigned to the department and optionally to a current department member. A manager or supervisor with assignment permission may later reassign it; each assignment remains in history.
3. The assigned employee or a current member of the assigned department can start work and submit responses. Responses are retained as sequenced records.
4. A manager or supervisor who is independent of the requester, assigned employee, and response author can accept a response or request clarification. A reviewed request may be closed by an independent authorized reviewer. Authorized managers/supervisors may reopen a closed request with a reason.
5. Users with assignment permission can prepare an escalation draft. The draft is recorded in the request history and is never sent automatically.

The role grants in migration `0011` are selective and are not evidence of business approval: Manager can view all, assign, review, and close; Supervisor can also create/respond; Officer can view scoped requests, create, and respond; Read-Only and System Administrator have no coordination permission by default. Department membership is separate from application authorization. Administrators who need operational coordination access require an explicitly approved grant through the bank's permission process.

Revision `0011` adds persistent requests, assignment history, responses, review records, and event history. It is forward-only and has only been rendered/inspected offline in this workspace; it has not been applied to a database. Request attachments, automatic reminders/escalations, and persistent coordination analytics are not implemented. Existing synthetic Intelligence coordination counts remain a separate in-memory demonstration and must not be described as metrics for these persistent requests.
