# EFM-FIR Status

## Current product scope

EFM-FIR is a standalone manual incident registry and historical information service for the Enterprise Fraud Management Division. Clari5 remains the bank's separate monitoring and investigation platform. EFM-FIR does not monitor or block transactions.

Implemented modules include authentication and user administration, incident registration/review, historical XLSX/CSV import, incident search and details, dashboard, incident CSV reports, reference data, audit trail, entity and victim profiles, and historical indicator lookup.

## Latest verification

Recorded during the latest role-flow review:

- Backend Python compilation: passed.
- Backend automated suite: **70 passed** against a newly created isolated PostgreSQL test database.
- Frontend TypeScript check: passed.
- Frontend production build: **not verified**. `npm run build` reached Vite but esbuild failed to start with `spawn EPERM`; the request to retry outside the sandbox was declined.
- Browser walkthrough: not run; browser automation is not configured.
- Configured application database: not queried during this review. Its last recorded read-only revision was `0005 (head)`; confirm the intended production database and revision through the release procedure before migration work.
- No migrations or configured application records were changed during this review.

Earlier isolated verification exercised migration 0004 to 0005 and recorded preservation of a synthetic incident. Do not treat that as production migration approval.

## Production blockers

1. Incident assignment is not implemented. `assigned_officer_id` exists, but there is no assignment endpoint/UI or assignment-scoped review queue.
2. Managers and supervisors share incident review rights. Both can close/reject incidents and confirm/reverse fraud classification; no separate final approval permission is present.
3. Officer and supervisor incident edits are not restricted by ownership, assignment, or incident status. Current permitted editors can modify other users' records and closed/rejected records.
4. Reference maintenance is partial: categories, types, branches, and channels can be added/configured, but category/type/branch correction or deactivation is not available. Status transitions and severity are fixed by application rules.
5. Reports cover incident/grouped summaries; entity/indicator history and victim-history reporting are not implemented.
6. Validate the historical Excel import against the bank-approved workbook, including status mapping, missing historical severity, duplicate rules, and attribution before importing operational records.
7. Security and operations work remains: login rate limiting/MFA/SSO, hardened browser session design, key rotation/recovery, review of legacy plaintext fields, tamper-evident audit protection, production logging/monitoring, backups/restores, reverse proxy/TLS/CSP, and disaster recovery.
8. Named-role browser acceptance, approved reference values, owner-supplied logo, and bank security/privacy/architecture approvals remain outstanding.

## Recent role-flow changes

- Draft submission is restricted to its registering user; reviewers cannot bypass that action through a direct status change.
- Officers may search victims using an exact protected identifier but cannot browse the full victim directory.
- Whitespace-only incident descriptions and status/intelligence review reasons are rejected by validation.
- Incident details now show authorized entity and indicator links plus related historical incidents. Users can search and explicitly link existing profiles/indicators or add a new indicator for the current incident; no profile is created from incident text.
- Identifier values in incident details remain masked unless the user has the indicator reveal permission. Revealed values generate an audit event.
- Entity names and aliases can identify possible matches but do not alone block a profile; duplicate protected identifiers still block duplicate entity creation. Indicators retain type-specific normalized matching.
- Navigation now labels the modules “People & Organizations” and “Identifiers & Indicators.”

No permission grants were expanded and no schema changes were made.
