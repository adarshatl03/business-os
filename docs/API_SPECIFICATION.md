# API Specification — BusinessOS v1

**Status:** proposed full v1 contract. Implemented routes currently generate `contracts/openapi.v1.json` for health, readiness, identity, organizations, memberships, invitations, tenant metadata export, deletion requests and operator suspend/unsuspend/mark-deleted. **Trace:** E03-10, E03, E04-11, E05–E19, E22. Align actual DRF serializers, routes and generated OpenAPI with this document in implementation. Resource IDs are UUIDs unless noted; `{id}` placeholders denote path parameters.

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
| Permissions | GET/POST `/roles`, PATCH `/roles/{id}` | Scoped roles/policies; audit |
| App | GET/POST `/organizations/{orgId}/applications` | List/create application |
| App | GET/PATCH `/applications/{id}/draft` | Authorized draft editor, expected revision |
| App | POST `/applications/{id}/validate`, `/applications/{id}/publish` | Validate/atomic publication |
| App | GET `/applications/{id}/versions`, `/applications/{id}/runtime` | Version history/published authorized manifest |
| App | POST `/applications/{id}/unpublish`, `/applications/{id}/archive` | Controlled lifecycle |
| App | POST `/applications/{id}/republish` | Compatible snapshot republish |
| Template | GET `/templates`, POST `/templates/{id}/install` | Supported versioned templates; idempotent install |
| Entity | POST `/applications/{id}/entities` | Add logical entity to draft |
| Entity | GET/PATCH `/entities/{id}/draft` | Schema edit, expected draft revision |
| Entity | GET `/entities/{id}/schema` | Authorized published schema, optional pinned version for authorized historical use |
| Metadata | GET `/entities/{id}/dependencies` | Impact report for builder |
| Migration | POST `/entities/{id}/migrations/preview`, `/entities/{id}/migrations` | Dry run and approved async execution |
| Forms/views | GET/POST `/entities/{id}/forms`, `/entities/{id}/views` | Draft form/view configuration |
| Forms/views | PATCH `/forms/{id}/draft`, `/views/{id}/draft` | Update draft; no direct publish |
| Rules/workflows | GET/POST `/entities/{id}/rules`, `/entities/{id}/workflows` | Draft rules/graphs |
| Rules/workflows | PATCH `/rules/{id}/draft`, `/workflows/{id}/draft` | Edit validated AST/state graph |
| Records | GET/POST `/entities/{id}/records` | List/create via generic service |
| Records | GET/PATCH/DELETE `/records/{id}` | Scoped read/edit/soft delete |
| Records | POST `/records/{id}/restore` | Authorized restore and conflict checks |
| Query | POST `/entities/{id}/records/query` | Typed filter, sort, projection, cursor |
| History | GET `/records/{id}/history` | Authorized masked audit/revision summary |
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
| Operator | `/admin/...` (separate reviewed routes) | Restricted tenant suspension, support grant, jobs and billing; no broad data access. Django `/admin/` currently requires an MFA-verified staff session. Tenant organization, workspace, membership, invitation and deletion-request admin pages return 403, and identity user admin pages also return 403. Implemented now: `POST /operator/organizations/{orgId}/suspend`, `/unsuspend` and `/mark-deleted` for staff operators. Mark-deleted hides the tenant and does not purge rows. Support grants remain E07. |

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

`PATCH /records/{id}` requires `expectedRecordVersion`, `schemaVersionId`, `changes` (map of field UUID to value), optional `unsetFieldIds` for removing optional values. Reject conflicting unset/change keys, forbidden fields, stale versions, system/status fields and invalid full record after merge. A successful mutation increments version. DELETE/restore require expected version via agreed body or header contract (proposed `If-Match: "record-<version>"` for DELETE). No blind last-write-wins. Record links are exposed as authorized lookup values; server maintains relational associations.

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

Idempotency contract: require `Idempotency-Key` on replay-sensitive create/publish/transition/import commit/template install/billing commands. Key format: `^[A-Za-z0-9._-]{8,128}$`. Scope by tenant, actor, operation and key. Store request hash and committed receipt in the same transaction as the mutation. Same key and same payload replay the recorded outcome only after current authorization. Same key and different payload return 409 `IDEMPOTENCY_KEY_REUSED`. Missing required key returns 400 `VALIDATION_FAILED`. Proposed retention 7 days minimum for command retries (confirm privacy and client retry window); domain uniqueness and state constraints continue to protect against duplicates after receipt expiry. Failed validation does not commit business effects. Never cache broad sensitive responses as receipts; store safe references and re-render the authorized response.

Async start returns 202 with `jobId`, `statusUrl`, state `queued`. Job status: queued/running/succeeded/failed/cancel_requested/cancelled with safe progress counts, retryability and result reference. Download/export result is authorized again at delivery, expires, and is invalidated on relevant access revocation. Imports preview without business writes, then commit explicit mapping/schema revision with bounded chunks; partial failures are reported, never shown as fully successful.

File upload allocates private random object key with tenant binding and limits. Finalize verifies actual object size/hash/type, sets quarantine/scan state; only ready files attach/download. Signed upload/download URLs are short-lived capabilities; use proxy download for sensitive revocation requirements. Billing webhook verifies provider signature/raw body, timestamp and provider event identity; replay-safe processing and reconciliation. If automated billing deferred, route is disabled; authorized manual subscription updates audit reason and period.

## 7. Contract test checklist

- [x] Generate OpenAPI from actual serializers/routes and validate examples against schema. Evidence: `contracts/openapi.v1.json`, `GET /api/v1/schema`, Pytest schema checks and `infrastructure/scripts/check-openapi.sh`. Remaining endpoint families are still unimplemented.
- [ ] Test auth/CSRF, tenant selector mismatch, foreign resource 404, field masks and revocation on every endpoint family.
- [ ] Test invalid input, unknown keys, decimal/date precision, stale revisions, key replay/different body.
- [ ] Test cursor misuse, bounded queries, data migration/version conflicts and export masking.
- [ ] Test task/action races, notification failure, quota race, upload scan and job retry.
- [ ] Document any contract change in ADR and update typed frontend client and fixtures.
