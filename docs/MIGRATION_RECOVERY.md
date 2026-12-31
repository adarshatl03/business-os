# Schema migration recovery

**Trace:** E11-10. This runbook covers local and later staging recovery for incompatible schema changes. It is not a production backup schedule and does not authorize restoring over live customer data.

## Recovery policy

Incompatible drafts cannot publish until an approved dry-run executes cleanly. Execution is transactional: the application, entities and live records lock in that order, the approved draft is re-scanned, unique reservations are rebuilt, live records pin to the new schema, and the published pointer moves in the same transaction.

If execution fails or the process stops before commit, PostgreSQL rolls the transaction back. The previous published version stays active. Record reads continue against each record's stored `schemaVersionId`. Builders can `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/migrations/recovery` to confirm the active version, live record count, unique reservation count, schema-pin mismatches and unique mismatches. The report omits record IDs and stored values.

Retry uses a new dry-run after stored rows satisfy the draft schema. Compatible rollback republishes an older snapshot only when live records still satisfy that snapshot. Do not rewrite a published snapshot to undo a completed migration.

Builders can `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/migrations/history` and `GET .../migrations/history/{runId}` to review the execute actor, preview/approve actors, progress, failure code and reconciliation counts. Failed attempts remain listed after the publish transaction rolls back. The report omits record IDs and stored values.

## Irreversible transforms

These changes cannot be reversed by republishing an older snapshot after live data has been interpreted under the new schema:

- Field type conversion
- Numeric precision or scale tightening
- Lookup relationship target changes
- Unique constraint enforcement after reservations exist

Recover those cases by restoring a verified backup into an isolated environment, reconciling counts, schema pins, unique reservations and tenant isolation, then cutting over. Compatible label, optional-field and unused-archive changes can still roll back when records remain valid.

## Local restore verification

`infrastructure/scripts/verify-local-restore.sh` dumps the local synthetic database, restores it into a throwaway database, compares public table counts and `records_entityrecord` counts, then drops the throwaway database. It refuses to restore over `businessos`. Production encrypted backups, object manifests and measured RPO/RTO remain E23.

Public live-record backfill against a draft schema is not a separate HTTP path yet. Execute still requires stored rows to satisfy the draft before the published pointer moves.
