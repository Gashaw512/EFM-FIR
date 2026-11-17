# EFM-FIR Status

## Current product scope

EFM-FIR is a standalone manual incident registry and historical information service for the Enterprise Fraud Management Division. Clari5 remains the bank's separate monitoring and investigation platform. EFM-FIR does not monitor or block transactions.

Implemented modules include authentication and user administration, incident registration/review, historical XLSX/CSV import, incident search and details, dashboard, incident CSV reports, reference data, audit trail, entity and victim profiles, and historical indicator lookup.

## Latest verification

Recorded during the latest registry usability review:

- Backend Python compilation: passed.
- Backend automated suite: latest completed run **70 passed** against an isolated PostgreSQL test database, including channel/branch filters and invalid date range coverage. The rerun for this UI-only refinement stalled before producing test output and was interrupted; it is not a passing run.
- Frontend TypeScript check: passed.
- Frontend production build: **not verified**. The latest `npm run build` reached Vite but esbuild failed to start with `spawn EPERM`.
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

## Current type-coded ID and dashboard increment

- Source now supports type-based IDs `WEG-{approved code}-{sequence}` with a per-fraud-type atomic counter, a read-only preview, database uniqueness, and retry-safe registration keys. Existing incident IDs and imported IDs are not rewritten.
- New forward-only Alembic revision 0006 is present but has **not** been applied or tested against a database in this increment. Revisions 0001–0005 were not modified.
- EFM Alert ID remains manual and optional in the existing `external_reference` field. Responsible Branch remains optional in the existing `branch_id` field. Missing branch records are included in the branch chart and can be filtered explicitly.
- Reference administration now supports creating and updating/deactivating/reactivating fraud types, subtypes, and branches; active reporting channels can be maintained. Hard deletion is not offered. Severity and workflow statuses remain controlled pending business approval.
- The incident CSV uses the original registration columns, includes generated IDs and control-gap data, and appends currency, responsible branch, and EFM Alert ID.
- Only `SC`, `GC`, and `UD` were explicitly provided as approved codes. Other existing fraud types remain unconfigured; administrators must enter the records owner's approved codes before registration is enabled for them.
- New backend tests, migration verification, frontend checks, and production build for this increment are pending. The isolated test PostgreSQL service at `localhost:54329` was unreachable and `TEST_DATABASE_URL` was not configured in this environment. No configured application database was accessed.

## Recent role-flow changes

- Draft submission is restricted to its registering user; reviewers cannot bypass that action through a direct status change.
- Officers may search victims using an exact protected identifier but cannot browse the full victim directory.
- Whitespace-only incident descriptions and status/intelligence review reasons are rejected by validation.
- Incident details now show authorized entity and indicator links plus related historical incidents. Users can search and explicitly link existing profiles/indicators or add a new indicator for the current incident; no profile is created from incident text.
- Identifier values in incident details remain masked unless the user has the indicator reveal permission. Revealed values generate an audit event.
- Entity names and aliases can identify possible matches but do not alone block a profile; duplicate protected identifiers still block duplicate entity creation. Indicators retain type-specific normalized matching.
- Navigation now labels the modules “People & Organizations” and “Identifiers & Indicators.”
- Incident Registry search now runs when submitted instead of on each keystroke; channel and branch filters use existing reference data, and reversed date ranges are explained before results are requested.
- Incident detail linking now lets users search for an existing entity before entering the association source, labels its current association status, and confirms indicator linking without implying a finding. This frontend-only refinement passed the TypeScript check; browser behavior remains unverified.
- Victim relationships are now included in Incident Details when the existing victim view/search permission is present. Incident-based victim creation and its link are saved in one API transaction, and existing `victim.edit` permission gates audited unlinking. Victim fields follow the existing masking permission; administrator oversight receives no victim association data. New API tests cover duplicate links, access differences, encrypted storage, history, unlink authorization, and invalid-incident atomicity. These newly added tests have **not run** because the isolated PostgreSQL test endpoint (`localhost:54329`) is unreachable in this environment.
- Verification for this increment: Python compilation passed; TypeScript check passed; `git diff --check` passed with only Git line-ending notices. Production build remains unverified because Vite/esbuild failed to spawn (`EPERM`). Browser UAT remains pending. No migration or database operation was performed.

No permission grants were expanded and no schema changes were made.
