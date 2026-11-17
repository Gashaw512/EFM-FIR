# Association removal policy recommendation

## Current state

EFM-FIR stores incident-to-entity, incident-to-indicator, and incident-to-victim links in separate association tables. Victim links have an audited removal endpoint. Entity and indicator associations have no removal endpoint. The entity association history records review-status changes, not link removal. Direct indicator links record their creator and creation time, but entity/indicator and victim/indicator links have no lifecycle fields.

The existing `entity.edit`, `victim.edit`, and `indicator.create` permissions do not explicitly establish who may remove an association. They should not be treated as approved removal authority by implication.

## Recommended business rule for EFM management approval

1. Allow removal only when a user with the relevant existing edit permission identifies an incorrect or duplicate association. Do not allow profile deletion as a side effect.
2. Require a reason of at least five characters. Preserve the linked profile and all incident records.
3. Mark the association inactive instead of erasing it. Retain who created it, who removed it, when it was removed, and the reason. A later correction may create a new active association without erasing the prior history.
4. Show inactive associations only in an authorized relationship-history view, clearly labeled “Removed association.” Do not include them in active relationship search or financial aggregation.
5. Record the action in the existing audit trail without storing decrypted identifiers or unnecessary personal information.
6. Do not permit removal of a profile's only link to affect that profile's status or historical record.

## Technical consequence

The current association tables do not have enough lifecycle fields to reliably represent inactive links across all three relationship types. After management approves the rule and confirms authority by role, propose a forward-only migration adding removal metadata (or a dedicated association-history structure where a composite association key cannot represent re-linking safely). Keep existing links active and preserve existing audit events. No schema or API changes are made by this recommendation.

## Decision requested

EFM management should confirm:

- Which existing roles may remove victim, entity, and indicator links.
- Whether the reason is mandatory for all removals.
- Whether removal is soft/inactive as recommended.
- Whether a second-person review is required for confirmed entity associations.

Until approved, keep entity and indicator unlinking unavailable. Existing victim unlink behavior remains governed by its current backend permission and audit implementation.
