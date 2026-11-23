# Historical Excel Import: Decision Paper and Technical Plan

**Status:** Implementation started. Forward-only migration 0007 is created but has not been applied. No application records or database were modified. Repository script head is 0007; the configured database revision is unverified because the isolated test PostgreSQL endpoint timed out.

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

This additive relaxation is needed to store unknown values without false zeroes, dates, descriptions, categories, or statuses. The business direction to retain incomplete rows and preserve unknown values as NULL is approved. Migration creation is complete; migration application is pending isolated verification and explicit deployment scheduling.

1. Change `incidents.incident_date` to nullable. `date_detected` is already nullable. Missing source detection dates will leave both fields NULL; existing values remain untouched.
2. Make the incident type/category and status references nullable so missing source references can be retained as incomplete. Existing FKs remain for non-NULL values. No placeholder reference values are created and existing records are not backfilled or rewritten.
3. Change `financial_impacts.currency`, `attempted_amount`, `successful_amount`, `total_exposure`, `actual_loss`, and `recovered_amount` to nullable. This prevents the current ORM defaults from creating unreported zero amounts, including total exposure that is absent from the workbook. Existing non-NULL amounts/currencies remain unchanged. Net loss remains derived and is unknown unless both loss and recovery are known.
4. Make `incidents.brief_description` nullable. Store NULL, not the display phrase; render `Imported with no value` in the UI for that known source-missing field. For other optional text fields, retain NULL and use that display label only where provenance confirms the source cell was empty.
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
4. When a supplied Net Loss exists but its component amounts are absent, reject that row with a clear reason because EFM-FIR derives net loss and has no approved independent source-net-loss field. Missing Net Loss is accepted and remains NULL unless both source components exist, in which case it is calculated and any supplied value is validated.
5. Continue using the authenticated user for `registered_by_id`; retain `Incident Registered By` from Excel separately in `reporting_officer`, displaying `Imported with no value` when that source field was blank.
6. Create a batch UUID and a content digest. Store batch UUID, digest, original Excel row number, source-present field names, missing field names, and outcome in audit JSON. Do not copy raw sensitive row values into audit logs. Use a deterministic registration request key based on file digest and row number to make exact retries idempotent.
7. Preview and commit should report each source row as complete, incomplete/requires attention, duplicate/rejected, or invalid/rejected with readable reason and the preserved/generated incident ID when available.
8. Commit all importable rows in one transaction; skip and report rejected rows. If persistence fails, roll back that transaction. Record batch counts and per-row import audit events. A stable request UUID derived from the source file digest and row number, plus existing unique request-key constraint, prevents generated-ID retries; duplicate source IDs remain rejected and never overwritten.
9. Expose import provenance and missing fields through the incident detail API. The detail UI should show an “Imported from Excel” marker, source-missing labels, original source row/batch reference, original Excel registrar, and authenticated importer. Existing audit history remains authoritative for subsequent corrections.
10. Update the normal edit experience for authorized completion of missing fields. Keep existing incident edit and review permissions; initial assignment of a missing status/category must use explicit approved permissions and create an audit/history event. Do not silently change the incident ID after completion.

## Reporting and dashboard impact

- Per-incident tables/CSV show blank monetary/date values as unrecorded, never `0.00` or a fabricated date. Currency remains blank/unknown where absent.
- Net loss is blank unless loss and recovered values are both present. Recovery rates are omitted where required denominators are unknown.
- Aggregates must separate known totals from incomplete-value counts; do not add unknown values as zero or combine currencies. Keep an explicit unassigned/unknown category, status, date, or currency bucket where a report needs to reconcile row counts.
- Dashboard trends exclude undated rows from dated time buckets but expose an undated count. Category/status charts retain an “Not recorded” bucket. Financial totals can group only records with a known currency and should indicate how many records have missing currency/amounts.
- CSV exports preserve row-level blank values and the appropriate source-missing label/metadata without exposing restricted personal or investigative data.

## Business decisions / safe implementation rules

1. Incomplete source rows may retain NULL description/category/status/date/financial data under the approved import direction. There is no default or placeholder business reference.
2. When an incomplete row has no EFM workflow status, an existing `incident.review` user may assign only the configured `Draft` status with a required reason. This uses existing backend permission and does not let an incomplete record skip submission. The original source status, if present, remains in import provenance and is not applied as workflow state until the row is complete.
3. If the source incident ID is blank, the existing allocator is used only when the matched active category has an approved code; otherwise the row is rejected.
4. A source Net Loss without both source loss and recovery components is rejected because it cannot be stored consistently as the system-calculated value.
5. Audit metadata retains SHA-256 file digest, batch UUID, source row, source column names, outcome, importer actor, and missing-field names. It stores no workbook content or raw customer row values.

The implementation commits all complete/incomplete rows in one transaction and reports rejected rows separately. Database failure rolls back all importable rows. Unknown currency remains NULL unless the user explicitly supplies the optional single-currency override. Branch and Clari5 references remain empty when missing.

## Flexible source-column mapping

- Preview detects recognized aliases and marks matches high-confidence only when a destination is unique. Colliding suggestions remain unmapped and are shown as ambiguous. The first 25 rows show mapped source values for operator review; those values are omitted from import responses and audit logs.
- Authorized import users can map each source column to an existing incident field, leave source fields unmapped, and preview validation again before commit. Populated unmapped columns are listed and require explicit exclusion confirmation; duplicate destination mappings are rejected.
- Reusable per-user templates are stored in browser local storage and contain header-to-field choices, not workbook rows. They are not synchronized across devices or protected by a server-side template API; import itself remains backend permission-checked. The selected header-to-field mapping is audited; unknown source values are not copied into audit logs, so operators must map them or explicitly confirm exclusion.
- Preview shows source values for the first 25 rows and offers a row-result CSV for the full validation set. The post-import result also offers a formula-protected CSV with successful, incomplete, and rejected rows. Mapped source values are excluded from that result download.
- The registry offers a backend-filtered incomplete-import view. Completion and submission continue through existing incident edit, review, and lifecycle controls. No additional workflow permission or status was introduced.
- Commit requires a fingerprint returned by preview. The fingerprint binds the submitted file, mapping, currency override, validated row outcomes, and resolved reference IDs; a mismatch requires a new preview. Import revalidates again at commit. This prevents accidental stale or changed mappings from being committed without review.
- This change uses the existing preview/import endpoints and introduces no schema migration or permission change.

### Incomplete-import registry filter correction (2026-11-23)

The incomplete-import filter's financial completeness predicate is an `EXISTS` against `financial_impacts`. The incident listing query also outer-joins that table for its response projection. SQLAlchemy's automatic correlation could remove the inner financial table from the subquery when composing the filtered row query. The service now explicitly correlates the `EXISTS` only to the incident row, retaining its own financial table source. No schema, stored values, import outcomes, permissions, or migration status changed. An API regression case combines incomplete filtering with status, sorting, pagination, and the ordinary status-filtered list. It remains unexecuted until the isolated PostgreSQL test service is available.

## Verification gate

Next verification: apply migration 0006→0007 only on a verified isolated PostgreSQL database; prove existing values are preserved; run import tests for complete/incomplete/rejected/duplicate rows, status deferral and normal post-import editing; run full backend tests against that isolated database and browser UAT. In this increment, Python compilation, TypeScript check, and production build pass; database tests did not run because `localhost:54329` timed out. No configured application database was accessed and no migration was applied.
