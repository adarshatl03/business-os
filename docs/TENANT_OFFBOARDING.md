# Tenant export and deletion orchestration

**Status:** design for E06-08. Implementation of jobs, export artifacts and purge belongs to E18, E19 and E24. This document does not authorize immediate tenant deletion.

## Goal

Close a tenant without losing the only copy of customer data, leaking another tenant's data, or leaving jobs, files and caches behind. Organization `close` currently moves `active` → `closing` and blocks writes. It does not export or delete rows.

## States

| State | Tenant writes | Export | Reopen | Purge |
|---|---|---|---|---|
| `active` | Allowed | Owner organization export is available; record CSV export requires `record.export` | Not applicable | Forbidden |
| `suspended` | Blocked | Owner organization export remains available; record CSV export requires current grants | Operator `POST /operator/organizations/{id}/unsuspend` | Forbidden |
| `closing` | Blocked | Owner organization export remains available until purge; record CSV export requires current grants | Owner may reopen until purge starts | Only through the orchestrated job |
| `deleted` | Hidden | Forbidden | Forbidden | Already completed; backups expire on their own schedule |

## Orchestration

1. Owner reauthenticates and requests closure. The organization becomes `closing`. Writes stop. Existing sessions stay valid for read/export only.
2. Queue a tenant-scoped export job (E18/E19). The job revalidates membership and owner/export grants at start and at download. Artifacts expire. Hidden fields stay masked.
3. After a successful export, or an explicit documented waiver, create a deletion request (E24). Immediate `DELETE FROM organizations` is rejected.
4. The deletion worker, using the organization ID from the persisted job rather than a client tenant header:
   - cancels queued tenant jobs
   - invalidates caches and search documents for that tenant
   - deletes objects, then tenant-owned rows in dependency order
   - marks the organization `deleted`
   - writes a completion audit that does not retain purged personal data
5. Restored backups must not resurrect a purged tenant. Backup expiry and restore checks are E23/E24.

## Integration points

| Concern | Owner epic | Rule |
|---|---|---|
| Durable jobs and retries | E19 | At-least-once delivery; idempotent purge steps; outbox for completion events |
| Export authorization and masking | E18/E07 | Actor grants at generation and download |
| Files and attachments | E17 | Delete objects only after metadata is marked for purge |
| Privacy, retention, legal hold | E24 | No hardcoded retention periods before review; holds block purge |
| Backups and restore | E23 | Documented expiry; restore reconciliation |
| Audit | E07 | Append-only closure/export/purge evidence |

## Forbidden shortcuts

- Hard-deleting an organization from the tenant UI or a synchronous API handler
- Cascading tenant deletion from a client-supplied organization ID without a persisted deletion request
- Purging before export opportunity or while a legal hold is active
- Using a runtime database role that can bypass tenant RLS to "just delete everything"

## Current implementation

- `POST /organizations/{id}/close` moves an active organization to `closing` and clears the post-close export marker. Reopen cancels a pending deletion request.
- `POST /organizations/{id}/export` is an owner-only reauthenticated package of current tenant metadata plus masked records, schema versions, file metadata and attachments. Records and attachments appear only when the owner also has `record.read` and `record.export`. Hidden fields and sensitive file checksums are omitted. A successful export records `last_metadata_exported_at`. It does not delete rows. Purge remains later work.
- `POST /organizations/{id}/deletion-requests` is owner-only, requires `closing`, a successful metadata export after the current close, CSRF and password reauthentication. It persists a pending request and does not delete rows or mark the organization deleted.
- Staff operators can suspend an active organization and unsuspend a suspended organization with `POST /api/v1/operator/organizations/{id}/suspend` and `/unsuspend`. These routes reauthenticate, bind the requested tenant, and return organization metadata only.
- Staff operators can mark a closing organization deleted with `POST /api/v1/operator/organizations/{id}/mark-deleted` after a pending deletion request. The route reauthenticates, hides the tenant, and does not remove rows.
- No tenant route deletes organization, workspace, membership or invitation rows as part of close or a deletion request.
- Legal holds, purge jobs and backup reconciliation remain E19/E23/E24.
