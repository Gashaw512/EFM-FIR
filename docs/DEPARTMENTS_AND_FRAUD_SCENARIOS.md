# Departments and Fraud Incident Type Ownership

## Domain model

EFM-FIR's existing **Fraud Incident Type** (`FraudType`) is the ownership classification. One type may have many incidents. Each type can have one effective primary department and optional supporting departments. The optional `FraudSubtype` remains classification detail; it does not create another ownership layer.

Department membership references existing EFM-FIR `AppUser` accounts. Membership is an organizational attribute and grants no application role or permission by itself. Membership changes are dated and audited. User category is derived from a user's active role assignments; the application uses the existing account, JWT, password lifecycle, and audit system for both EFM Users and Department Users.

## Departmental application access

The existing five roles remain the initial EFM system templates. Roles are now represented as database-backed definitions selected from the application-owned permission catalogue. The Department Request Participant template is a minimal Department-category role with request view/respond permissions only. Department-category roles are restricted to those request permissions in role validation and the runtime permission resolver. A Department User must also have an active, effective department membership; membership alone does not grant any permission. Department Users cannot access incident, entity, victim, indicator, report, or administration APIs.

The persistent coordination service applies department scope even if a `view_all` grant is accidentally present. The queue only returns requests assigned to an active department in which the user currently has effective membership. Department responses are limited to active department members. The response hides the incident database ID and requester identity from Department Users. EFM request creation requires a Fraud Type ownership mapping and limits the selected recipient to that type's effective primary or supporting departments. Missing or conflicting mappings stop request creation rather than guessing. The explicitly selected supporting department is the contextual authorization for that request; this implementation does not automatically dispatch or change incident ownership/status.

Revision `0013` is a new forward-only migration adding role category and lifecycle metadata. It preserves existing role-user and role-permission links and seeds a minimal department request role, but it has not been applied by this task. Existing system templates retain pre-existing sensitive grants; role editing cannot add new sensitive grants, though those existing grants can be retained or removed. No database connection or live account inventory was used. These are technical defaults and do not establish management or Information Security approval.

## Administration

Open **Reference Data → Fraud Incident Types** to configure department ownership for a type. Ownership changes require the existing `reference.manage` permission and a reason. Assignment history preserves prior effective periods. Manage department records, memberships, active state, and dates in **Reference Data → Departments & Membership**, using the existing `department.manage` and `department.membership.manage` permissions.

Do not configure unapproved bank departments or user memberships. Type ownership is a reference mapping only: it does not automatically assign an incident, restrict incident access, or change an incident's status.

## Incident workflow

Incident registration continues to use the existing Fraud Incident Type and optional subtype fields. The form may display the configured primary/supporting department for context. It does not add a second classification selector or silently assign the incident. Legacy and unconfigured types remain registrable under existing validation.

Incident Details shows the department mapping effective on the incident date. Conflicting preserved mappings are marked for review; the application does not choose one automatically.

## Legacy FraudScenario records

Revision `0010` was already introduced in this working branch and is not rewritten. `FraudScenario`, its ownership/history tables, and the nullable incident reference are retained as legacy storage so existing records and relationships are not deleted. New incident registration no longer creates or requires a FraudScenario, and the separate scenario administration API and screen are retired.

Forward-only revision `0012` creates FraudType-level ownership and copies every prior scenario ownership/history row with its source scenario and ownership IDs. Supporting departments are copied as well. Where scenarios under one type have conflicting overlapping mappings, all source mappings remain preserved and the type is explicitly flagged for administrator review. No mapping is selected automatically. Revision `0012` also revokes the obsolete scenario permission grants while retaining their permission catalog rows for traceability; ownership editing uses the existing `reference.manage` permission.

Revision `0012` has not been applied to any database. It was only rendered and reviewed offline. Do not seed departments or ownership until approved business values are supplied.
