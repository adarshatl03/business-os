# API Specification — BusinessOS v1

**Status:** proposed full v1 contract. Implemented routes currently generate `contracts/openapi.v1.json` for health, readiness, identity, organizations, memberships, invitations, tenant metadata export, deletion requests, operator suspend/unsuspend/mark-deleted, support grants, seeded role assignment, application list/create/detail/update, draft navigation, application entity attach/list/detail/update/detach/dependencies, draft field/option list/create/update/reorder/deprecate/archive, and generic record list/create/detail/replace/soft-delete/recycle-bin/restore. **Trace:** E03-10, E03, E04-11, E05–E19, E22. Align actual DRF serializers, routes and generated OpenAPI with this document in implementation. Resource IDs are UUIDs unless noted; `{id}` placeholders denote path parameters.

## 1. Transport and shared conventions

Trace: E03-10.

### 1.1 Versioning

- Public HTTP API version is the path prefix `/api/v1`. There is no unversioned business API.
- Compatible additive changes may stay in `/api/v1`: new optional fields, new endpoints, new error codes.
- Breaking wire changes require `/api/v2` or a documented compatibility window. Examples: removing a field, changing a type, changing auth, changing error shape.
- Metadata/application versions are independent of API version. A published `schemaVersionId` change is not an API version change. Clients refresh schema on `SCHEMA_VERSION_CONFLICT`.
- Unsupported API versions return 404 with `NOT_FOUND` and no business payload.

### 1.2 Transport

- HTTPS and same-origin session cookies for browser clients; CSRF token on unsafe requests. Public authentication endpoints rate-limited. No personal access tokens or external API keys in pilot.
- `X-Organization-Id` selects tenant for tenant-owned endpoints without organization in path. Server validates membership and checks every resource belongs to it. If both path and header supplied, they must match. Identity/global endpoints do not require tenant context.
- Content-Type `application/json` unless upload protocol specifies otherwise. Use UTC RFC 3339 timestamps, date-only `YYYY-MM-DD`, decimal strings and UUID IDs. Never send JSON floats as money.

### 1.3 Request IDs

- Every response includes `X-Request-Id`. Error bodies repeat the same value as `requestId`.
- If the caller sends `X-Request-Id`, accept it only when it matches `^[A-Za-z0-9._-]{8,128}$`. Otherwise generate an opaque server ID.
- Logs and audit rows store the request ID. They must not store secrets, session cookies or unauthorized field values.
- Request IDs are correlation tokens, not authorization.

### 1.4 Concurrency

- Mutable records require `expectedRecordVersion` or `If-Match: "record-<version>"`. Stale writes return 409 `RECORD_VERSION_CONFLICT` and change nothing.
- Draft configuration requires `expectedDraftRevision`. Stale draft writes return 409 `DRAFT_REVISION_CONFLICT`.
- Workflow commands require `expectedRecordVersion` and `expectedInstanceVersion`.
- Last-write-wins is forbidden. Successful mutations increment the relevant version.

### 1.5 Validation errors

See the error shape below. `VALIDATION_FAILED` uses HTTP 400. Each field error has `fieldId` when the field is visible to the actor, a stable field `code` (`REQUIRED`, `INVALID_TYPE`, `INVALID_FORMAT`, `OUT_OF_RANGE`, `UNKNOWN_FIELD`, `READ_ONLY`, `NOT_ALLOWED`), and a safe message. Invisible fields are omitted rather than named.

### Status codes and error shape

| Code | Meaning |
|---|---|
| 200 | Successful read/update/action or completed replay |
| 201 | Resource created |
| 202 | Async job accepted, not completed |
| 204 | Successful no-content operation |
| 400 | Malformed body, invalid metadata/data, invalid query |
| 401 | Missing/invalid authenticated session |
| 403 | Authenticated actor lacks permission/entitlement for known visible context |
| 404 | Resource nonexistent or not visible; do not disclose foreign-tenant existence |
| 409 | Stale revision, uniqueness, invalid transition, incompatible publication, key reuse, quota conflict |
| 413 | Payload too large |
| 415 | Unsupported media type |
| 429 | Rate/throughput limit, include Retry-After where meaningful |
| 503 | Temporary service unavailable or maintenance |

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Please correct the highlighted fields.",
    "fields": [{"fieldId": "2b9caad7-0001-4000-8000-000000000001", "code": "REQUIRED", "message": "Item name is required."}],
    "requestId": "req-opaque"
  }
}
```

Stable codes: `AUTH_REQUIRED`, `FORBIDDEN`, `NOT_FOUND`, `TENANT_CONTEXT_INVALID`, `VALIDATION_FAILED`, `MFA_ALREADY_ENABLED`, `RATE_LIMITED`, `SCHEMA_VERSION_CONFLICT`, `RECORD_VERSION_CONFLICT`, `UNIQUE_CONFLICT`, `DRAFT_REVISION_CONFLICT`, `INVALID_TRANSITION`, `NO_MATCHING_GUARD`, `AMBIGUOUS_GUARD`, `TASK_ALREADY_CLOSED`, `IDEMPOTENCY_KEY_REUSED`, `DEPENDENCY_EXISTS`, `ENTITLEMENT_REQUIRED`, `QUOTA_EXCEEDED`, `JOB_NOT_READY`, `MAINTENANCE`. Implemented identity and tenancy validation errors include `fieldId` using the serializer field name until canonical metadata field UUIDs exist. Compatible clients may also read `field`. Field-level messages and conflicts must not disclose invisible field values or identifiers. Re-check permission before returning an idempotent receipt.

## 2. Proposed endpoint inventory

The source plan's generic paths are preserved; additional routes are proposed for implementation coverage. Every tenant endpoint requires an authenticated and active tenant context unless explicitly identity/global. `: action` indicates a business command, not direct patch of protected state.

| Area | Method / path | Behavior |
|---|---|---|
| Identity | POST `/auth/register`, `/auth/verify-email`, `/auth/resend-verification` | Create/verify account; safe responses, expiring single-use digest tokens, resend throttling |
| Identity | POST `/auth/login`, `/auth/logout`, `/auth/logout-all`, `/auth/mfa/verify` | Session lifecycle and MFA challenge. Login, current-session logout, logout-all and MFA verify are implemented with CSRF and HttpOnly session cookies. Sessions expire after 8 hours. Deactivated accounts cannot keep a session. Privileged MFA enrollment is `/auth/mfa/enroll` and `/auth/mfa/confirm`. Enrollment and confirm cannot disable or replace an already enabled authenticator or rotate its recovery codes. |
| Identity | GET `/auth/csrf` | Issue CSRF cookie/token for unsafe browser requests |
| Identity | POST `/auth/password/forgot`, `/auth/password/reset` | Rate-limited recovery; no enumeration. Implemented with digest tokens, 1-hour expiry, single use and session revocation after reset. |
| Identity | GET `/auth/me` | Authenticated identity + session status; not raw grants. Implemented. |
| Organization | GET/POST `/organizations` | List memberships/create tenant. Implemented: authenticated list of the actor's non-deleted organizations, including suspended and closing; CSRF-protected create provisions the organization, default workspace and owner membership atomically. Client-supplied IDs are ignored. Duplicate slugs return 409 `UNIQUE_CONFLICT`. |
| Organization | GET/PATCH `/organizations/{orgId}` | Authorized settings only. Implemented: members can read active, suspended and closing organizations; owners can update name and timezone only while active. Foreign or deleted IDs return 404. |
| Organization | POST `/organizations/{orgId}/switch`, GET `/organizations/current` | Implemented tenant switch and current-organization resolution. Path, session and `X-Organization-Id` are selectors only; membership is revalidated on each request. Suspended and closing organizations remain switchable for read access. Mismatched selectors return `TENANT_CONTEXT_INVALID`. Foreign or deleted organization IDs return 404. |
| Organization | POST `/organizations/{orgId}/close`, `/organizations/{orgId}/reopen` | Implemented: owner reauthentication closes an active organization to `closing` without deleting data, and can reopen a closing organization. Suspend, unsuspend and mark-deleted are operator/orchestration actions; tenant APIs cannot delete rows. Implemented operator routes: `POST /operator/organizations/{orgId}/suspend`, `/unsuspend` and `/mark-deleted` require an MFA-capable staff session, CSRF and password reauthentication, bind the requested tenant, return organization metadata only, and do not require membership. Mark-deleted requires `closing` plus a pending deletion request and does not remove rows. Tenant owners cannot call these routes. |
| Membership | GET `/organizations/{orgId}/members` | Scoped list. Implemented for active members of the organization. |
| Membership | POST `/organizations/{orgId}/invitations`, `/invitations/{id}/accept` | Issue/accept scoped invitation. Implemented with owner-only issue, digest tokens, 7-day expiry, CSRF, duplicate pending 409, revoke, and accept only by the invited verified email. Foreign organization IDs return 404. Additional implemented routes: GET `/organizations/{orgId}/invitations` lists pending invitations for the owner without token digests; POST `/organizations/{orgId}/invitations/{invitationId}/revoke`. |
| Membership | PATCH/DELETE `/organizations/{orgId}/members/{id}` | Change grants/deactivate; protect last owner. Implemented: owner-only role assignment and membership revocation. Last owner cannot be demoted or removed. Revoked memberships lose subsequent organization access. |
| Organization | POST `/organizations/{orgId}/transfer-owner` | Implemented: owner reauthenticates with password and MFA when enabled, then atomically promotes the target member and demotes the previous owner. Last owner remains protected. |
| Permissions | GET/POST `/roles`, PATCH `/roles/{id}` | Scoped roles/policies; audit. Implemented now: owner `GET /organizations/{orgId}/roles`, `GET/POST /organizations/{orgId}/members/{membershipId}/roles` and `DELETE /organizations/{orgId}/members/{membershipId}/roles/{roleKey}` require `organization.roles.manage`, assign or revoke seeded role keys, bump `policyRevision` and audit the change. Custom role editing remains later. The last owner role cannot be removed. Owners use the organization Policy roles panel; the browser cannot grant a role the API would deny. |
| App | GET/POST `/organizations/{orgId}/applications` | Implemented: builders with `application.configure` list or create a blank draft on the default workspace. Create accepts `name` and optional `slug`, `description` and `icon`. Duplicate slugs return 409 `UNIQUE_CONFLICT`. Owner administration does not imply configure. Foreign or deleted organization IDs return 404. |
| App | GET/PATCH `/organizations/{orgId}/applications/{applicationId}` | Implemented application list/detail companion. PATCH requires `expectedDraftRevision` and may update `name`, `description` and `icon`. Stale revisions return 409 `DRAFT_REVISION_CONFLICT`. Closing organizations stay readable and reject writes. Proposed later path `/applications/{id}/draft` remains for richer draft editing. |
| App | GET/POST `/organizations/{orgId}/applications/{applicationId}/navigation`, PATCH/DELETE `.../navigation/{itemId}`, POST `.../navigation/reorder` | Implemented draft menu items for builders with `application.configure`. Create/update accept `label`, optional `sortOrder` and optional `targetEntityId`/`targetViewId` UUIDs. Reorder requires the full item ID list. Mutations need `expectedDraftRevision`. `targetEntityId` must name an active entity on the same application; view existence still waits on E15. |
| App | GET/PATCH `/applications/{id}/draft` | Authorized draft editor, expected revision |
| App | POST `/applications/{id}/validate`, `/applications/{id}/publish` | Validate/atomic publication |
| App | GET `/applications/{id}/versions`, `/applications/{id}/runtime` | Version history/published authorized manifest |
| App | POST `/applications/{id}/unpublish`, `/applications/{id}/archive` | Controlled lifecycle |
| App | POST `/applications/{id}/republish` | Compatible snapshot republish |
| Template | GET `/templates`, POST `/templates/{id}/install` | Supported versioned templates; idempotent install |
| Entity | GET/POST `/organizations/{orgId}/applications/{applicationId}/entities` | Implemented: builders with `application.configure` list active entities or attach a draft entity. POST accepts `expectedDraftRevision`, `name` and optional `alias`. Duplicate aliases return 409 `UNIQUE_CONFLICT`. Stale drafts return 409 `DRAFT_REVISION_CONFLICT`. |
| Entity | GET/PATCH/DELETE `/organizations/{orgId}/applications/{applicationId}/entities/{entityId}` | Implemented companion. GET/PATCH require an active entity. PATCH updates `name` with `expectedDraftRevision` and keeps the alias. DELETE archives the entity; navigation references return 409 `DEPENDENCY_EXISTS`. Archived aliases stay reserved. Closing organizations stay readable and reject writes. |
| Entity | GET/POST `/organizations/{orgId}/applications/{applicationId}/entities/{entityId}/fields`, GET/PATCH/DELETE `.../fields/{fieldId}`, POST `.../fields/reorder` | Implemented draft field metadata for builders with `application.configure`. Create accepts `expectedDraftRevision`, `label`, `fieldType` and optional alias, description, flags, default, validation and configuration. PATCH may update label, description, flags, default, validation, configuration and `status` `active`/`deprecated`; sending `alias` or `fieldType` returns 400 `VALIDATION_FAILED`. Alias and type stay immutable after create. DELETE archives the field without deleting the row. Reorder requires the full active/deprecated field ID list. Mutations bump entity and application draft revisions. Lists return editable `fields` and historical `archivedFields`. Archived fields stay readable. System fields cannot be deprecated or archived. Attachment create is rejected until E09-09/E17. Duplicate aliases return 409 `UNIQUE_CONFLICT`; stale drafts return 409 `DRAFT_REVISION_CONFLICT`. Closing organizations stay readable and reject writes. Form/view/rule archive blocking waits on E11. |
| Entity | GET/POST `.../fields/{fieldId}/options`, PATCH/DELETE `.../options/{optionId}`, POST `.../options/reorder` | Implemented choice-option metadata. Options keep stable UUIDs when labels change. DELETE archives the option without deleting the row; archived IDs remain in field payloads. Labels stay unique after archive. Create/update/reorder/archive require `expectedDraftRevision`. Reorder uses active option IDs only. Non-choice fields reject option writes. |
| Entity | GET/PATCH `/entities/{id}/draft` | Schema edit, expected draft revision |
| Entity | GET `/entities/{id}/schema` | Authorized published schema, optional pinned version for authorized historical use |
| Metadata | GET `/organizations/{orgId}/applications/{applicationId}/entities/{entityId}/dependencies` | Implemented impact report for builders. Lists navigation items and non-archived fields; forms, views and workflows are empty until those metadata types exist. `canDetach` is false when a navigation item still references the entity. Proposed later path `/entities/{id}/dependencies` remains. |
| Migration | POST `/entities/{id}/migrations/preview`, `/entities/{id}/migrations` | Dry run and approved async execution |
| Forms/views | GET/POST `/entities/{id}/forms`, `/entities/{id}/views` | Draft form/view configuration |
| Forms/views | PATCH `/forms/{id}/draft`, `/views/{id}/draft` | Update draft; no direct publish |
| Rules/workflows | GET/POST `/entities/{id}/rules`, `/entities/{id}/workflows` | Draft rules/graphs |
| Rules/workflows | PATCH `/rules/{id}/draft`, `/workflows/{id}/draft` | Edit validated AST/state graph |
| Records | GET/POST `/entities/{id}/records` | List/create via generic service. Implemented as `/organizations/{organizationId}/entities/{entityId}/records`. Create requires `schemaVersionId`, `data` and `Idempotency-Key` matching `^[A-Za-z0-9._-]{8,128}$`. Missing or invalid keys return 400 `VALIDATION_FAILED`. Same key and payload replay the current authorized record after re-checking create permission. Same key with a different payload returns 409 `IDEMPOTENCY_KEY_REUSED`. List is bounded after `own`/`assigned`/`all` record-scope filtering. Team/department is not a pilot default. Assigned scope currently matches none until workflow tasks exist. Duplicate unique values return 409 `UNIQUE_CONFLICT`. The server assigns auto-number values; client writes to those fields are rejected. |
| Records | GET/PATCH/DELETE `/records/{id}` | Scoped read/edit/soft delete. Implemented as `/organizations/{organizationId}/records/{recordId}`. GET/create/PATCH/DELETE responses include `ETag: "record-<version>"`. PATCH requires `schemaVersionId`, `changes` and optional `unsetFieldIds`, plus `expectedRecordVersion` or `If-Match`. DELETE requires `expectedRecordVersion` or `If-Match`. Missing both, a malformed If-Match, or a body/header mismatch returns 400. Stale versions return 409 `RECORD_VERSION_CONFLICT` and change nothing. PATCH merges with the stored record, then revalidates the complete writable result. Responses omit unreadable fields and include `lookups` with `recordId` and `missing` for readable lookup fields. Writes require field `write`. Hidden field IDs are omitted from error payloads. Duplicate unique values return 409 `UNIQUE_CONFLICT`. DELETE of a referenced record returns 409 `DEPENDENCY_EXISTS`. Soft delete releases unique reservations. Lookup cycles are rejected. |
| Records | GET `/entities/{id}/records/deleted` | Recycle bin. Implemented as `/organizations/{organizationId}/entities/{entityId}/records/deleted`. Requires `record.read` and record scope. Returns scoped soft-deleted records with `deletedAt`. Hidden field IDs are omitted. Closing organizations stay readable. |
| Records | POST `/records/{id}/restore` | Authorized restore and conflict checks. Implemented as `/organizations/{organizationId}/records/{recordId}/restore`. Requires `record.delete`, record scope and `expectedRecordVersion` or `If-Match`. Restore revalidates the stored writable payload, lookup targets and unique reservations. Occupied unique values return 409 `UNIQUE_CONFLICT` and leave the record deleted. Missing or deleted lookup targets return 400. Stale versions return 409 `RECORD_VERSION_CONFLICT`. Success clears `deleted_at`, increments `recordVersion`, rewrites links and unique reservations, and appends a restore revision plus `record.restore` audit event. There is no record purge route; soft-deleted rows stay until restore or later tenant offboarding. |
| Query | POST `/entities/{id}/records/query` | Typed filter, sort, projection, cursor |
| History | GET `/records/{id}/history` | Implemented as `/organizations/{organizationId}/records/{recordId}/history`. Requires `record.read` and record scope. Returns masked snapshots and diffs, including after soft delete. Hidden field IDs are omitted. |
| Audit | GET `/organizations/{orgId}/audit-events` | Implemented: auditor `audit.read` lists recent tenant events. Owner and employee are denied. Responses reapply secret redaction. |
| Workflow | POST `/records/{id}/transitions/{transitionId}` | Canonical transition command |
| Inbox | GET `/workflow-tasks`, `/workflow-tasks/{id}` | Authorized current/history tasks |
| Inbox | POST `/workflow-tasks/{id}/complete`, `/workflow-tasks/{id}/reassign` | Same transition service / controlled reassignment |
| Files | POST `/files/uploads`, `/files/{id}/finalize` | Allocate private upload; verify checksum/scan |
| Files | GET `/files/{id}`, POST `/files/{id}/download` | Metadata / short-lived authorized download URL |
| Files | POST `/records/{id}/attachments`, DELETE `/records/{id}/attachments/{attachmentId}` | Authorized link/unlink |
| Imports | POST `/entities/{id}/import` | Create staged import preview job |
| Imports | POST `/imports/{id}/commit` | Commit validated preview version and mapping |
| Exports | POST `/entities/{id}/export`, `/organizations/{orgId}/export` | Queue authorized export. Implemented now: owner-only synchronous `POST /organizations/{orgId}/export` reauthenticates and returns the current tenant metadata package (organization, workspaces, active members, invitations without token digests). Record/file export jobs remain E18. Foreign or deleted organization IDs return 404. |
| Jobs | GET `/jobs/{id}`, POST `/jobs/{id}/cancel` | Status/progress, controlled cancellation |
| Notifications | GET `/notifications`, POST `/notifications/{id}/read` | Current user's notification state |
| Billing | GET `/organizations/{orgId}/subscription`, `/organizations/{orgId}/usage` | Effective entitlements and usage |
| Billing | POST `/billing/webhooks/{provider}` | Only when enabled; signature + event dedupe; no user session |
| Offboarding | POST `/organizations/{orgId}/close`, `/organizations/{orgId}/deletion-requests` | Authorized staged request, reauthentication and export safeguards. Close sets `closing`. After a successful metadata export, the owner can persist a deletion request. Neither route deletes rows. Purge follows [tenant offboarding](TENANT_OFFBOARDING.md). |
| Operator | `/admin/...` (separate reviewed routes) | Restricted tenant suspension, support grant, jobs and billing; no broad data access. Django `/admin/` currently requires an MFA-verified staff session. Tenant organization, workspace, membership, invitation, deletion-request, policy and support-grant admin pages return 403, and identity user admin pages also return 403. Implemented now: `POST /operator/organizations/{orgId}/suspend`, `/unsuspend` and `/mark-deleted` for staff operators. Mark-deleted hides the tenant and does not purge rows. Support: operator `GET/POST /operator/organizations/{orgId}/support-grants` and `GET /operator/organizations/{orgId}/support-view`; owner `GET /organizations/{orgId}/support-grants` plus approve/revoke. Grants need MFA, reason, 5–120 minute duration and owner `support.grant.approve`. Support-view returns the current member directory and does not impersonate a member. Record reads stay denied until a records-scope grant exists and record routes call `authorize_support`. |

The `/api/v1` prefix is omitted from table paths for brevity. Draft configuration routes operate on the owning app revision. Destructive/privileged operations require explicit permission and audit; implementation may refine HTTP verbs with ADR and OpenAPI review.

## 3. Records: request and response

```http
POST /api/v1/entities/{entityId}/records
X-Organization-Id: {organizationId}
Idempotency-Key: {client-generated-key}
Content-Type: application/json
```

```json
{
  "schemaVersionId": "2b9caad7-0002-4000-8000-000000000001",
  "data": {
    "2b9caad7-0001-4000-8000-000000000001": "Office equipment",
    "2b9caad7-0001-4000-8000-000000000002": 5,
    "2b9caad7-0001-4000-8000-000000000003": "60000.00"
  }
}
```

A successful response (201) returns ID, entity/schema version, recordVersion, authorized data, permitted actions and safe system metadata. Sample omits other template-required fields for brevity; production validation must enforce the complete schema.

```json
{
  "id": "2b9caad7-0003-4000-8000-000000000001",
  "schemaVersionId": "2b9caad7-0002-4000-8000-000000000001",
  "recordVersion": 1,
  "status": "draft",
  "data": {"2b9caad7-0001-4000-8000-000000000001": "Office equipment"},
  "allowedActions": ["edit", "submit", "withdraw"]
}
```

`PATCH /records/{id}` requires `schemaVersionId`, `changes` (map of field UUID to value), optional `unsetFieldIds` for removing optional values, and either `expectedRecordVersion` or `If-Match: "record-<version>"`. Reject conflicting unset/change keys, forbidden fields, stale versions, system/status fields and invalid full record after merge. A successful mutation increments version. DELETE requires the same body or `If-Match` contract. Restore remains unimplemented. No blind last-write-wins. Record links are exposed as authorized lookup values; server maintains relational associations.

## 4. Query and pagination

```json
{
  "filter": {"op": "gte", "left": {"fieldId": "2b9caad7-0001-4000-8000-000000000003"}, "right": {"type": "decimal", "value": "50000.00"}},
  "sort": [{"fieldId": "2b9caad7-0001-4000-8000-000000000003", "direction": "desc"}],
  "select": ["2b9caad7-0001-4000-8000-000000000001"],
  "pageSize": 50,
  "cursor": null
}
```

Pagination contract: return `items`, `nextCursor`, `hasMore`; optional authorized `total` only if requested and within cost budget. Proposed default `pageSize` 50, max 100; reject larger values with `VALIDATION_FAILED`. Max 3 sort fields, stable ID tie-breaker, nulls last. Cursor is an opaque signed token scoped to tenant, actor/policy revision, entity/schema and normalized query fingerprint; invalid, expired or mismatched cursor is rejected with `VALIDATION_FAILED`. Cursor is not snapshot isolation: concurrent updates may shift membership/order; clients refresh. Export needs an explicit consistent snapshot/cutoff policy rather than claiming UI paging is a snapshot. Deny filtering, sorting, searching or aggregation on restricted fields; authorization predicate applies before query. Search indexed authorized fields only. Offset pagination is not the v1 record-query contract.

Filter expressions use the v1 AST in [SYSTEM_DESIGN](SYSTEM_DESIGN.md) section 5: allowlisted operators, typed literals, no implicit coercion, explicit `is_null` / `is_missing`, depth/node/`in`-list caps, and rejection of unreadable fields.

## 5. Publish and transitions

`POST /applications/{id}/publish` body `{"expectedDraftRevision": 7}` returns immutable `applicationVersionId` and published timestamp. Validation issues include safe metadata paths; conflict on stale draft, incompatible migration or references. `validate` never changes active version. Publish idempotent with request key where retries possible.

```http
POST /api/v1/workflow-tasks/{taskId}/complete
X-Organization-Id: {organizationId}
Idempotency-Key: {client-generated-key}
```

```json
{
  "transitionId": "2b9caad7-0004-4000-8000-000000000001",
  "expectedRecordVersion": 2,
  "expectedInstanceVersion": 1,
  "comment": "Approved against the request."
}
```

Return new state, record/instance versions, authorized task result. Do not accept target status, approver identity or condition result as authoritative input. Validate pinned definition, current task membership/role, state, guards, comments and no self-approval. For record transitions without task, use same service with appropriate allowed action. Stale or closed task: 409, no new effects. Request-changes/reject comments required per template policy.

## 6. Idempotency, jobs, files, billing

Idempotency contract: require `Idempotency-Key` on replay-sensitive create/publish/transition/import commit/template install/billing commands. Record create implements this contract. Key format: `^[A-Za-z0-9._-]{8,128}$`. Scope by tenant, actor, operation and key. Store request hash and committed receipt in the same transaction as the mutation. Same key and same payload replay the recorded outcome only after current authorization. Same key and different payload return 409 `IDEMPOTENCY_KEY_REUSED`. Missing required key returns 400 `VALIDATION_FAILED`. Record-create receipts expire after 7 days; domain uniqueness and state constraints continue to protect against duplicates after receipt expiry. Failed validation does not commit business effects. Never cache broad sensitive responses as receipts; store safe references and re-render the authorized response. Publish, transition, import, template and billing idempotency remain later tasks.

Async start returns 202 with `jobId`, `statusUrl`, state `queued`. Job status: queued/running/succeeded/failed/cancel_requested/cancelled with safe progress counts, retryability and result reference. Download/export result is authorized again at delivery, expires, and is invalidated on relevant access revocation. Imports preview without business writes, then commit explicit mapping/schema revision with bounded chunks; partial failures are reported, never shown as fully successful.

File upload allocates private random object key with tenant binding and limits. Finalize verifies actual object size/hash/type, sets quarantine/scan state; only ready files attach/download. Signed upload/download URLs are short-lived capabilities; use proxy download for sensitive revocation requirements. Billing webhook verifies provider signature/raw body, timestamp and provider event identity; replay-safe processing and reconciliation. If automated billing deferred, route is disabled; authorized manual subscription updates audit reason and period.

## 7. Contract test checklist

- [x] Generate OpenAPI from actual serializers/routes and validate examples against schema. Evidence: `contracts/openapi.v1.json`, `GET /api/v1/schema`, Pytest schema checks and `infrastructure/scripts/check-openapi.sh`. Remaining endpoint families are still unimplemented.
- [ ] Test auth/CSRF, tenant selector mismatch, foreign resource 404, field masks and revocation on every endpoint family.
- [ ] Test invalid input, unknown keys, decimal/date precision, stale revisions, key replay/different body.
- [ ] Test cursor misuse, bounded queries, data migration/version conflicts and export masking.
- [ ] Test task/action races, notification failure, quota race, upload scan and job retry.
- [ ] Document any contract change in ADR and update typed frontend client and fixtures.
