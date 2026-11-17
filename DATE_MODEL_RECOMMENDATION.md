# Incident Date Model Recommendation

## Current behavior

- `incidents.date_detected` stores the detection date for records created through the current form.
- `incidents.incident_date` is non-null and is currently populated from `date_detected` during creation. The application therefore cannot state that these are distinct dates.
- `incidents.date_reported` is nullable, but its business meaning is not consistently defined as the date EFM registered the record.
- `created_at` is the system registration timestamp. For historical imports, it represents the import into EFM-FIR, not necessarily the original date an officer registered the source record.
- Existing records must not be reinterpreted or backfilled based on these assumptions.

## Recommended meanings

1. **Date occurred**: when the event is known to have happened. Support exact, approximate range, or unknown.
2. **Date detected**: when the event was identified by the reporting source; continue using the existing `date_detected` field.
3. **Date registered in EFM-FIR**: system timestamp `created_at`. If the records owner needs the original registration date from a historical workbook, capture it separately as source data; do not substitute it for `created_at`.

## Proposed forward-only schema change, pending approval

Add nullable columns to `incidents`:

- `occurrence_date_from DATE NULL`
- `occurrence_date_to DATE NULL`
- `occurrence_date_precision VARCHAR(12) NULL`, constrained to `Exact`, `Approximate`, or `Unknown`

Validation rules: `Exact` requires equal from/to dates; `Approximate` requires an ordered date range; `Unknown` requires both dates null. Until the records owner approves the mapping rules, new values remain unset. Keep the existing `incident_date` unchanged for compatibility; do not backfill it into occurrence dates.

## Compatibility and import implications

- Existing API fields and historical reports continue to use their current date fields until a separately reviewed migration and API contract are approved.
- New incident forms may capture the new occurrence date only after approval. A blank occurrence date remains valid.
- Historical import maps only explicitly approved source columns. It must not treat detection date or report date as occurrence date by default.
- The migration would be additive and preserve all existing records. No migration was created or applied for this recommendation.

## Business decisions required

- Confirm that an approximate date is best represented as a lower/upper date range.
- Confirm acceptable ranges and whether a precision reason/source is required.
- Confirm the source workbook column, if any, that represents original registration date.
- Confirm the legacy meaning of `incident_date` before changing any display or report label.
