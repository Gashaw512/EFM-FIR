# Departments and Fraud Incident Type Ownership

## Domain model

EFM-FIR's existing **Fraud Incident Type** (`FraudType`) is the ownership classification. One type may have many incidents. Each type can have one effective primary department and optional supporting departments. The optional `FraudSubtype` remains classification detail; it does not create another ownership layer.

Department membership references existing EFM-FIR `AppUser` accounts. Membership is an organizational attribute and grants no application role or permission. Membership changes are dated and audited.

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
