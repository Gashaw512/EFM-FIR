# Historical Excel Import: Decision Paper and Technical Plan

**Status:** Design only. No source code, database records, or migrations have been changed. Migration 0007 is proposed only; it has not been created or applied. The repository migration chain currently ends at 0006; this does not verify the configured database revision.

## Agreed direction from EFM

- Import valid rows even when other rows are rejected.
- Preserve unknown optional text as NULL and display `Imported with no value` where appropriate.
- Preserve missing dates and financial amounts as unknown; never substitute a date or zero.
- Leave branch and Clari5 Alert ID empty when the source does not supply them.
- Record original Excel row, batch reference, and authenticated importer separately from the historical registrar.
- Return per-row outcomes: complete, incomplete/requires attention, or rejected.
- Make imported incidents available for authorized completion through the normal EFM-FIR workflow.
- Preserve source/import provenance and audit later corrections.
- Do not invent categories, statuses, currencies, or other reference values.

## Current implementation findings

- Parser: `backend/app/services/incident_import.py`; endpoints and row persistence: `backend/app/api/incidents.py`; request/response contracts: `backend/app/schemas/incident_import.py`; UI: `frontend/src/pages/IncidentRegistry.tsx`.
- The parser accepts blank channel, fraud subtype, severity, control gap, and historical registrar cells. It rejects blank incident description, detection date, financial loss, recovered amount, net loss, category, and status. Currency can be supplied through the existing explicit per-import override. The parser currently requires all recognized column headers even when values are optional.
- Import commit is all-or-nothing: any invalid row blocks every row. Preview returns valid/invalid totals; commit returns only the imported count.
- `incidents.incident_date`, `fraud_type_id`, and `status_id` are non-null. `date_detected` and branch/Clari5 reference fields are nullable. `registered_by_id` is a required authenticated user FK. `brief_description` is non-null; severity, subtype, control gap, branch, and external reference are nullable.
- All `financial_impacts` numeric columns and `currency` are non-null. Application projections also format missing amounts as zero, and calculations assume values exist. The Excel workbook does not include amount involved/total exposure, so the importer currently leaves its model default of zero.
- The import records `INCIDENT_IMPORTED` and `INCIDENT_IMPORT_COMPLETED` audit actions. Those events do not currently include source row, missing source fields, or a source workbook hash. Normal incident edits audit changed field names; raw old/new values are intentionally not needed for this provenance design.
- Historical import preserves a supplied incident ID. If the source ID is blank, the existing type-code ID allocator can generate one only when a valid fraud category with an approved code is available. It must not use a fabricated type code.

## Proposed database change: forward-only Alembic 0007

This additive relaxation is needed to store unknown values without false zeroes, dates, categories, or statuses. It requires management/records-owner approval before migration creation or application.

1. Change `incidents.incident_date` to nullable. `date_detected` is already nullable. Missing source detection dates will leave both fields NULL; existing values remain untouched.
2. Make the incident type/category and status references nullable only if EFM management approves retaining such rows as incomplete historical records. Existing FKs remain for non-NULL values. No placeholder reference values are created and existing records are not backfilled or rewritten.
3. Change `financial_impacts.currency`, `attempted_amount`, `successful_amount`, `total_exposure`, `actual_loss`, and `recovered_amount` to nullable. This prevents the current ORM defaults from creating unreported zero amounts, including total exposure that is absent from the workbook. Existing non-NULL amounts/currencies remain unchanged. Net loss remains derived and is unknown unless both loss and recovery are known.
4. Make `incidents.brief_description` nullable only if management approves importing a row with no source description. Store NULL, not the display phrase; render `Imported with no value` in the UI for that known source-missing field. For other optional text fields, retain NULL and use that display label only where provenance confirms the source cell was empty.
5. No new table is proposed. Reuse `registration_request_id`/`registration_payload_hash` for safe retry handling and existing audit JSON for batch/row provenance. Do not modify migrations 0001–0006.

### Migration/API compatibility impacts

- Incident list/detail schemas must allow NULL detection/incident date, category, status, currency, and financial values. Existing IDs and values remain unchanged.
- Queries that currently inner-join category/status references must become outer joins for incomplete imported rows. Search, ordering, filters, dashboard groupings, exports, and reports must preserve such records and label missing values as unrecorded; they must not silently drop them or treat unknown money as zero.
- For a nullable `status_id`, status history is created only when a source status exists. Later initial status assignment needs an explicitly authorized path and must record a history event from no status. Existing transition rules remain unchanged.
- For a blank source incident ID, use the existing allocator and approved type code. If both the source ID and required approved type code are unavailable, reject that row with a clear reason; no generic ID code is proposed.
- Currency is NULL only when neither the source row nor an explicit officer-provided currency override supplies it. Unknown-currency amounts are not combined with any currency group.
- Destructive operations, defaults, data backfills, and changes to existing records are out of scope.

## Import/API implementation plan after approval

1. Normalize headers; allow absent optional columns and represent each absent/blank source field in `missing_fields`.
2. Keep missing optional text fields NULL. Render the exact label `Imported with no value` for source-missing text only where useful and supported by row provenance; do not persist it as a business value. A missing required brief description needs the nullable-field decision above; do not invent a description.
3. Parse dates and decimals only when present. Malformed values, invalid precision, recovery greater than known loss, inconsistent supplied net loss, unsupported non-empty references, and duplicate supplied IDs are rejected. Calculate net loss only when both financial inputs exist. If inputs are absent, preserve NULL and flag the record incomplete.
4. When a supplied Net Loss exists but its component amounts are absent, do not treat it as a calculated value. Preserve the source value in row-level import audit/provenance and mark it for review; records-owner approval is needed on whether this case is incomplete or rejected.
5. Continue using the authenticated user for `registered_by_id`; retain `Incident Registered By` from Excel separately in `reporting_officer`, displaying `Imported with no value` when that source field was blank.
6. Create a batch UUID and a content digest. Store batch UUID, digest, original Excel row number, source-present field names, missing field names, and outcome in audit JSON. Do not copy raw sensitive row values into audit logs. Use a deterministic registration request key based on file digest and row number to make exact retries idempotent.
7. Preview and commit should report each source row as complete, incomplete/requires attention, duplicate/rejected, or invalid/rejected with readable reason and the preserved/generated incident ID when available.
8. Commit all importable rows in one transaction; skip and report rejected rows. If persistence fails, roll back that transaction. Record batch counts and per-row import audit events. Reprocessing the exact workbook must not create duplicate incidents.
9. Expose import provenance and missing fields through the incident detail API. The detail UI should show an “Imported from Excel” marker, source-missing labels, original source row/batch reference, original Excel registrar, and authenticated importer. Existing audit history remains authoritative for subsequent corrections.
10. Update the normal edit experience for authorized completion of missing fields. Keep existing incident edit and review permissions; initial assignment of a missing status/category must use explicit approved permissions and create an audit/history event. Do not silently change the incident ID after completion.

## Reporting and dashboard impact

- Per-incident tables/CSV show blank monetary/date values as unrecorded, never `0.00` or a fabricated date. Currency remains blank/unknown where absent.
- Net loss is blank unless loss and recovered values are both present. Recovery rates are omitted where required denominators are unknown.
- Aggregates must separate known totals from incomplete-value counts; do not add unknown values as zero or combine currencies. Keep an explicit unassigned/unknown category, status, date, or currency bucket where a report needs to reconcile row counts.
- Dashboard trends exclude undated rows from dated time buckets but expose an undated count. Category/status charts retain an “Not recorded” bucket. Financial totals can group only records with a known currency and should indicate how many records have missing currency/amounts.
- CSV exports preserve row-level blank values and the appropriate source-missing label/metadata without exposing restricted personal or investigative data.

## Decisions requiring management/records-owner confirmation

1. Confirm which existing role/permission should assign an initial status when `status_id` is NULL. No new permission or default status is proposed; existing `incident.review` is the candidate only if records owners confirm it covers initial assignment.
2. Approve whether missing required incident type/category, status, or brief description may be retained as NULL incomplete fields; no default reference or text will be invented. Confirm which existing role/permission may later assign an initial missing status or type/category.
3. Confirm how to handle a row with both a blank source Incident ID and missing type/code. The safe proposal is reject that row until an approved type/code is known, because an official EFM-FIR ID cannot be allocated without it.
4. Confirm whether a supplied Net Loss with missing loss or recovery components is retained as unverified source metadata (incomplete) or rejected. It must not be represented as a calculated net loss.
5. Confirm the source workbook hash and row number may be retained in audit metadata. The proposal stores no workbook contents or raw customer values in audit events.

The direction to import valid rows while reporting invalid rows, preserve absent amounts/dates/references as NULL, and leave absent branch/Clari5 values empty is approved for planning. The proposed implementation commits all complete and incomplete-but-storable rows in one transaction and reports rejected rows separately; database failure rolls back the importable set. Unknown currency remains NULL; no currency default is proposed. Retaining a row without required description, type/category, or status remains pending the owner decision above.

## Verification gate

After decisions and migration approval: test migration 0006→0007 on a verified isolated PostgreSQL database; prove existing values are preserved; test incomplete, complete, rejected, duplicate/retry and partial batches; test role restrictions, audit/provenance, nullable-aware reports, and normal post-import edits; run Python compilation, full backend tests against the isolated database, TypeScript check, frontend build, and browser UAT. No configured application database may be used for destructive verification.
