# Tenant export and deletion orchestration

**Status:** design for E06-08. Implementation of jobs, export artifacts and purge belongs to E18, E19 and E24. This document does not authorize immediate tenant deletion.

## Goal

Close a tenant without losing the only copy of customer data, leaking another tenant's data, or leaving jobs, files and caches behind. Organization `close` currently moves `active` → `closing` and blocks writes. It does not export or delete rows.

## States

| State | Tenant writes | Export | Reopen | Purge |
|---|---|---|---|---|
| `active` | Allowed | Allowed when E18 exists | Not applicable | Forbidden |
| `suspended` | Blocked | Operator decision | Operator unsuspend later | Forbidden |
| `closing` | Blocked | Required before purge | Owner may reopen until purge starts | Only through the orchestrated job |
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

- `POST /organizations/{id}/close` and `/reopen` change status only.
- `mark_organization_deleted` exists for later orchestration tests and does not remove rows.
- No tenant route deletes organization, workspace, membership or invitation rows as part of close.
