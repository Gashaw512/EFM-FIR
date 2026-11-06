# EFM-FIR Phase 3 Design Proposal

**Status:** Proposed for review; no implementation or migration has begun.  
**Scope:** Close the Phase 2 dashboard/RBAC correctness gaps, implement the incident registry, and establish reviewed data contracts for victims, entities, and relationships before building those modules. Keep FastAPI, SQLAlchemy 2, PostgreSQL, Alembic, Pydantic, React, TypeScript, Vite, and Tailwind.

## Goals and boundaries

- Deliver a usable, manually operated Fraud Incident Registry with explicit authorization, validation, history, and audit.
- Fix dashboard monetary reporting before its totals are used for operational decisions.
- Give System Administrators restricted oversight visibility without implicitly granting incident modification, exports, sensitive-field access, or other high-risk operations.
- Establish entity/victim/provenance and encryption designs now; implement their workflows in the later controlled step after the required key and data policies are approved.
- Preserve existing tables and records. All schema changes use new forward-only Alembic revisions. Existing migrations `0001` and `0002` remain unchanged.
- No Clari5 integration or dependency. The seeded source value `Clari5 Identified` should be reviewed and renamed/retired as a reference-data decision before Phase 3 form release.

## A. Dashboard financial reporting

### Proposed API contract

Keep incident counts and chart counts as counts. Replace the three unqualified monetary scalar fields in `DashboardSummary` with a `financial_totals_by_currency` collection. Each entry contains an ISO currency code and currency-specific attempted, successful, exposure, actual-loss, recovered, and outstanding amounts. Example:

```json
{
  "financial_totals_by_currency": [
    {
      "currency": "ETB",
      "total_exposure": "1200.00",
      "actual_loss": "900.00",
      "recovered_amount": "150.00",
      "outstanding_loss": "750.00"
    },
    {
      "currency": "USD",
      "total_exposure": "200.00",
      "actual_loss": "100.00",
      "recovered_amount": "25.00",
      "outstanding_loss": "75.00"
    }
  ]
}
```

Return decimal amounts as canonical decimal strings with the scale defined by the currency/approved accounting policy. This avoids converting `NUMERIC(18,2)` into binary floating point in JSON and JavaScript. The UI should group totals by currency and format digit groups without converting through JavaScript `number`. The service aggregates in PostgreSQL with `GROUP BY currency`; it never sums values across currencies. No default or implicit FX conversion is provided. An approved conversion methodology would require a separately versioned rate source, rate date, and audit trail, and is outside this phase.

The incident detail stores the original currency for each financial amount. If one incident can contain different original currencies, financial figures are represented as one row per incident/currency. Currency-specific precision must be confirmed with Finance; do not assume every future currency uses two fractional digits.

## B. System Administrator oversight permissions

### Proposed permission model

Add an explicit `incident.oversight.view` permission, assigned to System Administrator. Keep it separate from existing operational permissions. Dashboard and incident overview endpoints accept either the existing `incident.view` or this new permission; the permission check is explicit on every backend route. Add authorization tests before exposing the administrator dashboard.

The oversight response is read-only and limited to registry oversight fields: incident reference, incident date, branch/department where policy permits, fraud type, status, assigned team/owner where policy permits, and currency-grouped aggregate financial values. It excludes unmasked account/telephone/device identifiers, victim/entity names, and other directly identifying data. Narrative display requires a separate decision because manually entered descriptions can contain personal information.

System Administrator does not receive `incident.create`, `incident.edit`, `incident.review`, `export.records`, or sensitive-field reveal/search permissions by implication. Existing `user.manage`, `reference.manage`, and `audit.view` remain explicit grants. The permission for sensitive record access remains a separately governed grant and should be assigned only after the role matrix is reviewed by EFM and information security. Backend response filtering is mandatory; hiding UI fields is not sufficient.

The current `incident.view` remains the operational view permission for existing roles, subject to field-level policy. Any future split between general viewing and sensitive-field viewing must be explicit in both route authorization and serializers.

## C. Encryption and keyed lookup

### Proposed cryptographic mechanism

- Use the installed `cryptography` library's AES-256-GCM for authenticated encryption. Generate a fresh random 96-bit nonce per encryption. Store a versioned envelope containing format version, key identifier, nonce, and ciphertext/tag. Include table, row UUID, and field name as authenticated additional data so ciphertext cannot be copied undetected to another field/record.
- Use a separate independent secret for HMAC-SHA-256 exact lookup. Normalize each indicator by type before lookup; include the indicator type and normalization version in the HMAC input. Do not use a plain hash for account or phone values.
- Keep encryption and HMAC keys outside PostgreSQL and source control. The preferred production source is the bank-approved secrets manager/KMS. Local development may use injected environment secrets only with synthetic records. Validate key encoding, length, active key ID, and key availability at startup; fail closed if an enabled operation cannot use its key.
- Store key IDs with encrypted values and HMAC indexes. Rotation uses active and retiring keys: new writes use the active key, lookups compute candidate HMACs for both versions during the migration window, and a controlled re-encryption/re-index job advances old rows. Record key version, counts, failures, and completion without logging plaintext.
- Audit sensitive reveals and exact indicator searches with user, purpose/reference where policy approves, time, and result count. Audit payloads never include raw identifiers or decrypted values. Mask by default; sensitive reveal is a separate permission.

### Field coverage and migration safety

Encrypt victim name, account reference, phone, government/customer identifiers, and other approved direct identifiers. Encrypt entity identifier values and sensitive entity claims. Transaction references and device/telephone/account indicators need a policy decision; if exact search is required, store ciphertext plus a type-scoped HMAC. Free-text narratives and notes need a handling policy because they may contain identifiers even when the structured fields are encrypted.

The present models contain plaintext entity names/aliases/address and plaintext customer/supporting references in addition to encrypted-column placeholders. Do not claim protection until every approved sensitive field is covered by write/read serializers and response permission filtering. A future migration must preflight row counts and key availability, preserve existing values, support safe backfill/rollback, and avoid irreversible plaintext removal until encrypted reads have been verified. No destructive data rewrite is included in the first incident-only migration.

This proposal depends on approved key custody, rotation, backup/recovery, and service-account access design. It does not make `.env` a production key-management system.

## D. Data model proposal

The model separates the incident facts, financial rows, relationships, party records, and review/provenance events. Existing model/table names should be reused where compatible; new Alembic revisions add/alter constraints and columns without editing `0001` or `0002`.

### Incident aggregate

**`Incident`** remains the case record with backend-generated unique `incident_ref`; incident/detected/reported dates; fraud type/subtype; source; status; branch/department; descriptions; reporting and assignment users; and created/updated/registered-by metadata. External/transaction references must be classified before deciding whether their columns remain plaintext. User-entered identifiers must be treated as confidential and excluded from logs.

**`FinancialImpact`** becomes one row per `(incident_id, currency)`, preserving the original currency. It holds exact `Numeric` values for attempted amount, successful amount, exposure, actual loss, and recovery. Outstanding is calculated per currency and is not stored. Add nonnegative constraints. The domain owner must approve whether successful amount must be no greater than attempted amount and whether actual loss must be bounded by successful amount; those relationships are not universally safe assumptions. Prefer prohibiting recovery above actual loss and recording corrections as separately authorized, audited adjustments. If the existing adjustment-note exception must remain, define how a negative outstanding amount is represented before implementation.

### Status, notes, evidence, and audit

- Each status change creates an `IncidentStatusHistory` row in the same transaction as the incident update, recording prior/new status, actor, timestamp, and required reason for governed transitions. A service-level transition table defines allowed moves; direct status edits are not exposed.
- Investigation notes are append-only entries with author/time/type and follow-up date. Editing or redacting a note requires a governed correction event, not silent overwrite.
- `EvidenceMetadata` remains a reference to private bank-approved evidence storage. Phase 3 may capture evidence references only; it does not upload or serve files. File upload/download requires storage, scanning, retention, and authorization design in a later phase.
- Every incident create/update/status/relationship/financial action writes an audit event in the same database transaction. Audit snapshots use an allowlisted, redacted field set, never credentials, raw identifiers, or unfiltered request bodies. Database-level append-only enforcement is part of audit governance work.

### Entity registry and incident associations

**`Entity`** is an identity/profile record, not a fraud verdict. Keep identity type and stable internal reference separate from allegations or relationship conclusions. Direct identifiers and approved sensitive attributes are encrypted. Avoid duplicate individuals where safe exact HMAC matching is possible, but return only masked matches unless the caller has an explicit permission.

**`EntityIdentifier`** stores identifier type, encrypted value, normalization version, HMAC lookup value, and HMAC key ID. It is not sufficient by itself to prove the identifier belongs to a person.

**`IncidentEntity`** is the incident-specific association. It carries role in the incident, association state (`Suspected`, `Under Review`, `Confirmed`, or `Not Substantiated`), confidence, source, evidence reference, and created-by metadata. The incident association, not the global person record, is where a review conclusion belongs. An association may be marked confirmed only by an authorized review transition with recorded evidence/source and reason. Incident mention alone never sets a person or association to confirmed.

Add **`EntityReviewHistory`** (or equivalent append-only event rows) to record each association state/confidence change, reviewer, timestamp, reason, source, and evidence reference. Define whether confidence is a controlled scale or categorical value; do not accept arbitrary free-form values.

### Victim registry and links

**`Victim`** is a separately permissioned registry profile with a generated internal reference, encrypted direct identifiers, masked display values, and created/updated metadata. A victim is not treated as an entity suspect based on overlap; any identity link requires explicit review and audit.

**`IncidentVictim`** links an incident to a victim, records victim-specific reported exposure/loss/recovery only with an explicit currency, and has a clear role/status/source. These amounts are exact decimals and nonnegative. Add application validation under a transaction/parent-row lock so per-victim allocations do not exceed the incident total for the same currency, if EFM confirms these are allocations rather than independently reported estimates. Existing legacy link rows must be inspected and backfilled from the incident's single existing financial currency where unambiguous; no guessed currency or silent loss of values.

### Incident-to-incident relationships

Reuse **`RelatedIncident`** with a controlled relationship type, author, timestamp, and rationale. Enforce no self-links and one canonical pair per relationship type so reverse-direction duplicates cannot be created. Relationship semantics must state whether links are symmetric (for example, same campaign) or directional (for example, supersedes/derived from); directional types preserve source/target order. Existing links, if any, require a duplicate/conflict preflight before adding a canonical uniqueness constraint.

### Data integrity and indexes

New revisions should add indexes from concrete list/search predicates: incident date/status/type/branch/assignee, financial incident/currency, entity HMAC/type, victim HMAC, relationship endpoints, status-history incident/time, and audit occurrence/user/record reference. Review `EXPLAIN` against representative synthetic datasets before adding broad indexes. Add check constraints for valid currency shape, amount nonnegativity, no self-links, controlled statuses/types, valid confidence, and date chronology only after confirming business definitions. Use unique constraints for generated references and intended association identity.

## Phase 3 implementation sequence

1. **Close design inputs:** confirm incident fields, ID format, reference values (including source labels), currency precision, financial definitions, transitions, assignment rules, sensitive narrative handling, oversight response, and role permission map.
2. **Baseline contracts and permissions:** add focused regression tests for currency-separated dashboard responses and the new view-only administrator oversight permission. Keep writes, export, and sensitive reveal denied to administrators unless separately approved.
3. **Schema revision:** create a new forward migration for only approved Phase 3 changes. Preflight row counts/constraints and inspect generated SQL. Do not alter `0001`/`0002`, drop tables, or recreate databases. Preserve current financial and relationship records during uniqueness/index changes.
4. **Financial and incident services:** implement exact decimal validation, incident reference generation, filters/pagination, role checks, transition history, and audit writes as transactional services.
5. **API:** add create/list/detail/update/status/related-incident routes and required active-reference reads. Use response models with field allowlists and explicit oversight serialization.
6. **Frontend:** replace incident placeholder with list/filter/table, registration form, detail/edit views, status history, and currency-grouped summaries. Reuse current UI components, palette, and Lucide icons.
7. **Verification:** synthetic backend tests for permission matrix, concurrency/uniqueness, validation, all status transitions, audit redaction, mixed currencies, and pagination; frontend tests/contract tests; migration upgrade on disposable PostgreSQL; frontend production build. Report exact commands and results.
8. **Entity/victim cryptography implementation gate:** do not implement or import personal identifiers until key source/rotation, sensitive-field permissions, provenance vocabulary, confidence definitions, retention, and existing-data migration procedure have separate approval. Their schema contract is designed here; their complete feature delivery remains Phase 4.

## Decisions still requiring business/security review

These are proposed defaults, not silently settled policies:

1. Official incident ID pattern and sequence allocation/concurrency behavior.
2. Required incident fields and accepted fraud/source/subtype/status/branch/department reference values.
3. Financial definitions and valid relationships among attempted, successful, exposure, actual loss, recovery, and victim allocations; currency precision and accepted currency list.
4. Status transitions, mandatory reasons, who may review/close/reopen, assignment rules, and separation of duties.
5. Oversight-visible fields, narrative access, and the complete permission matrix for all five roles. Proposed default: System Administrator gets redacted view-only oversight and no incident write/export/unmask grants.
6. Which structured fields and free-text areas are confidential; who may search/reveal them and how reveal purpose is recorded.
7. Approved key manager/provider, key formats, rotation overlap, disaster recovery, and whether local-development environment keys are allowed for synthetic data.
8. Entity confidence scale, provenance requirements, evidence standard for `Confirmed`, association state transitions, and correction/reversal process.
9. Victim/entity deduplication and whether the same person can have distinct victim and entity profiles without an approved link.
10. Relationship types and which are symmetric versus directional; safe migration of any pre-existing relationship rows.
11. Policy for the existing `Clari5 Identified` reference value in a standalone manually entered registry.

## Risks and guardrails

- Existing dashboard money values are currently mixed across currencies. Correct the contract before presenting amounts as authoritative.
- The existing model's entity/victim columns include plaintext values; configuration keys do not currently encrypt them. Do not load real personal data.
- The existing audit JSONB can store arbitrary values; new audit producers must use allowlists and redaction.
- `0001` creates its schema from live metadata, so fresh-install replay is not a historically frozen schema definition. New revisions must be explicit and verified on both supported upgrades and a fresh disposable install without rewriting existing history.
- The test fixture rebuilds `public` in its configured database. Continue using a verified disposable test database only; never use the development/production URL for pytest.
- Full incident registry development remains gated on review of this design and the listed domain/security decisions. No Phase 3 implementation was started in this preparation step.
