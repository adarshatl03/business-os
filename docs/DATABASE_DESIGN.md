# Database Design — BusinessOS

**Version:** 0.2 • **Status:** proposed logical design; bootstrap, identity, tenancy, policy, audit, application, entity metadata, form metadata, view metadata, record storage, record link, unique-value, auto-number sequence, idempotency receipt, record revision, saved-filter, query-index, import-preview, import-job and file metadata migrations exist, remaining tables are unimplemented • **Trace:** E03, E05, E06–E12, E16–E19, E22–E24. See [system design](SYSTEM_DESIGN.md) and [ADR-002](adr/0002-tenancy.md), [ADR-003](adr/0003-dynamic-data.md), [ADR-010](adr/0010-global-email-identity.md). US-03-02 evidence for persistence, uniqueness, indexes, transactions and migrations is in sections 4–8. This is not a complete runnable schema.

## 1. Storage strategy and conventions

PostgreSQL shared database; tenant-scoped relational tables for integrity and metadata; JSONB dynamic field values keyed by immutable field UUID. Missing keys, JSON null, empty strings and empty lists stay distinct. Stable UUID primary IDs; every tenant-owned row has non-null `organization_id`. Use composite unique `(organization_id, id)` on referenced tenant resources and composite FKs with tenant ID on every tenant-owned relationship, including entity/record/version consistency where required. Core global users and platform plan definitions are explicitly classified global; tenant membership joins are protected. No table-per-customer-entity for MVP. No EAV for primary record storage.

Ownership (E03-03, proposed): organization is the isolation and data-ownership boundary. Each organization has one default workspace in the pilot; workspace is a grouping of applications, not a second tenant. Entities are application-local in the MVP and are not shared across applications. See [system design](SYSTEM_DESIGN.md) section 3.

UTC `timestamptz` for instants; PostgreSQL date or canonical ISO date for date-only; exact Decimal/numeric for monetary calculations and billing; JSONB money values canonical decimal strings with scale enforced. No floating point authority. Explicit enums/check constraints for status; immutable versions cannot be updated by normal runtime role. Audit actor can be a user or explicit system actor; preserve minimal historical identity subject to retention. IDs never reused.

## 2. Logical ER model

```mermaid
erDiagram
    USERS ||--o{ MEMBERSHIPS : belongs
    ORGANIZATIONS ||--o{ MEMBERSHIPS : includes
    ORGANIZATIONS ||--o{ WORKSPACES : owns
    WORKSPACES ||--o{ APPLICATIONS : contains
    APPLICATIONS ||--o{ APPLICATION_VERSIONS : publishes
    APPLICATIONS ||--o{ ENTITIES : defines
    ENTITIES ||--o{ ENTITY_VERSIONS : versions
    ENTITIES ||--o{ ENTITY_FIELDS : identifies
    ENTITY_VERSIONS ||--o{ ENTITY_RECORDS : validates
    ENTITIES ||--o{ ENTITY_RECORDS : stores
    ENTITY_RECORDS ||--o{ RECORD_LINKS : source
    ENTITY_RECORDS ||--o{ RECORD_REVISIONS : history
    ENTITY_RECORDS ||--o{ RECORD_UNIQUE_VALUES : reserves
    ENTITIES ||--o{ WORKFLOWS : defines
    WORKFLOWS ||--o{ WORKFLOW_VERSIONS : versions
    WORKFLOW_VERSIONS ||--o{ WORKFLOW_INSTANCES : pins
    ENTITY_RECORDS ||--o{ WORKFLOW_INSTANCES : runs
    WORKFLOW_INSTANCES ||--o{ WORKFLOW_TASKS : assigns
    WORKFLOW_INSTANCES ||--o{ WORKFLOW_EVENTS : records
    ENTITY_RECORDS ||--o{ RECORD_ATTACHMENTS : links
    FILES ||--o{ RECORD_ATTACHMENTS : references
    ORGANIZATIONS ||--o{ AUDIT_LOGS : owns
    ORGANIZATIONS ||--o{ OUTBOX_EVENTS : owns
```

Diagram is simplified; all tenant-owned edges include tenant constraints. A workflow instance may have historical predecessors; at most one active instance per record/workflow in pilot.

## 3. Logical table dictionary

| Table/group | Essential columns beyond PK and tenant where applicable | Invariant |
|---|---|---|
| users, sessions, email verification tokens, password reset tokens, MFA challenges and recovery codes | UUID user; stored email is trim+casefold; password hash; state `pending_verification` / `active` / `deactivated`; `email_verified_at`; MFA secret/enabled flags; verification, reset, MFA challenge and recovery digests with expiry/use; Django session cookie/expiry | Global identity; unique normalized email; active requires verified email; TOTP secrets are encrypted at rest; recovery and one-time tokens stored as digests and consumed once; password reset revokes existing sessions; logout-all deletes every Django session for the account; no plaintext recovery secrets. |
| organizations | UUID tenant ID; slug, name, timezone, status `active` / `suspended` / `closing` / `deleted`, policy revision, last metadata export time | Unique normalized slug; UUID primary key is immutable; last owner cannot be demoted; owner transfer reauthenticates and atomically keeps at least one active owner. `active` allows writes; `suspended` and `closing` are read/switch only; `deleted` is hidden. Close sets `closing` without deleting rows. A successful metadata export records `last_metadata_exported_at`. |
| memberships, invitations | user, provisional `owner` / `member` role, active/revoked membership; invitation digest, expiry, use state | Unique active membership per organization/user; unique pending invitation per organization/email; consume invite once; invitation secrets stored as digests |
| workspaces | organization, name, default flag | One default per organization initially; `UNIQUE (organization_id, id)` |
| organization deletion requests | organization, requested_by, status `pending` / `cancelled` | Unique pending request per organization; creating a request does not delete tenant rows |
| roles, role_assignments, permission_policies, field_permissions | organization, role key, membership assignment, scope IDs, actions/effect, predicates, field access | Default deny; seeded `owner` / `builder` / `manager` / `employee` / `auditor` roles; composite same-tenant FKs; FORCE RLS. Field permissions store a field UUID. Missing field rows hide the field. Field create seeds employee write, manager read and auditor read. Owner administration does not imply record access. `policy.resolution` combines assigned-role grants: most specific matching scope wins, deny overrides allow at that scope, and hidden field access wins. `policy.authorization` is the central default-deny service used by current organization admin and record routes. `policy.record_scope.apply_record_scope` applies `own`/`assigned`/`all` predicates to record querysets before list bounds. Team/department is not a pilot default. |
| applications | workspace, draft revision, active version pointer, status | Implemented as `applications_application`: tenant, workspace, slug, name, description, icon, draft revision, status and active version. Composite same-tenant FKs; FORCE RLS. Active pointer belongs to the same application/tenant. Draft status cannot hold a published pointer. Unpublished and archived applications may keep the preserved published pointer so historical records stay readable. |
| application_versions | app ID, sequence, manifest, checksum, published actor/time | Implemented as `applications_applicationversion`: immutable sequence, source draft revision, format-version-1 manifest JSON, SHA-256 checksum, publisher and published time. Runtime role has SELECT/INSERT only. Draft revisions stay on the application row and do not rewrite a published manifest. Retrying publication of the same source draft revision returns the existing version. |
| application_modules, navigation_items | app/version, target entity/view, order | Implemented now as draft `applications_navigationitem` rows with label, order and entity/view UUIDs. Published navigation is frozen in the version manifest. Navigation writes require an active entity on the same application. Draft validation reports missing entities and unresolved view IDs. Composite entity/view FKs wait on E09/E15. |
| schema_migration_previews | application, draft revision, dry-run report, approval | Implemented as `applications_schemamigrationpreview`: tenant-scoped dry-run reports with checksum, creator, optional approver and FORCE RLS. Approval does not publish or rewrite records. |
| schema_migration_runs | application, preview, actor, status, progress, failure, reconciliation | Implemented as `applications_schemamigrationrun`: tenant-scoped execute attempts with FORCE RLS. Status is `running`, `succeeded` or `failed`. Failed rows survive a rolled-back publish. Reconciliation stores counts only. |
| entities | app, stable logical ID, archived status | Implemented as `entities_entity`: tenant, application, name, alias, draft revision, draft form selection, status and active version. Composite same-tenant FKs; FORCE RLS. Aliases stay unique per application after archive. `draft_form_selection` stores a format-version-1 document of create/edit/view form IDs and later view bindings. |
| entity_versions | entity, sequence, immutable schema JSON | Implemented as `entities_entityversion`: immutable sequence, schema JSON, checksum, publisher and published time. Runtime role has SELECT/INSERT only. |
| entity_fields, field_options | stable field IDs, entity, option IDs, archived state | Implemented as `entities_entityfield`: UUID, alias, label, description, type, required/unique/read-only/searchable/indexed, default JSON, validation list, configuration object, `sort_order` and active/deprecated/archived status. Alias and type stay immutable after create. Labels are display-only; record JSONB keys stay field UUIDs after a label change. `sort_order` is unique per entity among active and deprecated fields. Text-family configuration stores `minLength`, `maxLength` and `trim`. Text and multiline fields may also store a bounded `pattern`. Field `validation` lists store `requiredWhen`, `readOnlyWhen`, `constraint`, `visibleWhen` and `defaultWhen` rules that reference format-version-1 condition documents. `defaultWhen` values must match the field type. Visibility and default rules cannot form recursive field cycles. Condition-hidden stored values are retained; writes that change those values are rejected. Form runtime evaluates those rules after permission masks and omits rules that reference unreadable fields. Numeric configuration stores integer bounds or decimal `precision`/`scale` plus optional bounds; currency also stores a 3-letter code. Date-family configuration stores optional min/max bounds. Implemented as `entities_entityfieldoption`: stable option UUID, field, label, sort order and active/archived status. FORCE RLS and composite same-tenant FKs. Labels stay unique per field after archive. Field aliases stay unique per entity after archive. Archive sets status and keeps the row. |
| entity_relationships | source/target entity and field, cardinality, delete policy | Same tenant; app-local in MVP |
| entity_records | entity, schema_version, data JSONB, record_version, creator/updater, deleted_at | Implemented as `records_entityrecord`: tenant, entity, pinned schema version, JSONB object payload, positive `record_version`, creator/updater, timestamps and `deleted_at`. Composite same-tenant FKs require the schema version to belong to the same entity. FORCE RLS. Soft delete keeps the row. Generic CRUD services persist validated canonical payloads through the ORM. Create applies field defaults. The server writes record-id and audit system fields into JSONB. List, get, update and delete apply authorized `own`/`assigned`/`all` record scopes before any bound or lookup. The server assigns auto-number values on create and preserves them on update. |
| record_links | source record/field, target record, relationship | Implemented as `records_recordlink`: same-tenant source/target records, source field, relationship UUID and FORCE RLS. Composite FKs keep source and target on the configured entities. One target per source field. Create/PATCH rewrite links from validated lookup values. JSONB still stores the lookup UUID as a denormalized copy. Delete defaults to restrict while active incoming links exist. Cycles are rejected. Missing, deleted or unauthorized targets are marked on read. |
| record_unique_values | entity, field, normalized canonical value, record | Implemented as `records_recorduniquevalue`: same-tenant entity, field, record and canonical text with FORCE RLS and composite FKs. Unique `(organization, entity, field, canonical_value)` enforces uniqueness without scanning JSONB. Create/PATCH reserve non-null, non-missing values. Missing, JSON null and optional blank text skip reservation. Soft delete releases the reservation. Restore re-reserves those values and returns 409 `UNIQUE_CONFLICT` if another active record now holds them. |
| record_sequences | entity, field, next_value | Implemented as `records_recordsequence`: one same-tenant counter per auto-number field, positive `next_value`, FORCE RLS and composite FKs. Create locks the row, allocates, increments and formats `prefix`/`pad`. Gaps are allowed; committed numbers are never reused. |
| record_revisions | record, version, schema_version, restricted snapshot/diff, actor/time | Implemented as `records_recordrevision`: append-only create/update/delete/restore snapshots and diffs, linked audit event, FORCE RLS and composite FKs. Runtime role has SELECT/INSERT only. History APIs re-apply current field masks. Retention of raw historical values remains a privacy decision. |
| forms, form_versions, form_layouts | stable form ID, entity, version, layout/rules | Implemented as `forms_form` and `forms_formversion`: stable form UUID, entity, draft revision and format-version-1 layout JSON. Layout nodes are `section`, `group`, `columns` and `field` and reference stable field UUIDs. Field type, required and validation stay on the entity. Published form versions are immutable; runtime has SELECT/INSERT only. Draft layout JSON is the implemented `form_layouts` document. Composite same-tenant FKs and FORCE RLS apply. Draft form HTTP APIs persist layout JSON on `forms_form`. Application publish freezes active forms into `forms_formversion` and stores those IDs plus `formSelections` in the manifest. Runtime reads published snapshots, omits fields the actor cannot read, and returns server-provided create defaults. Selected runtime uses the frozen action or view form. Studio preview uses the web field registry; the entity editor persists draft layout, form properties and action selection edits, and previews synthetic samples plus create/edit/view modes without writing live records. |
| views, view_versions | stable view ID, entity, config | Implemented as `views_view` and `views_viewversion`: stable view UUID, entity, draft revision and format-version-1 grid JSON. The document stores columns, labels, sort, query-language filters, available actions and form references. Field type stays on the entity. Published view versions are immutable; runtime has SELECT/INSERT only. Composite same-tenant FKs and FORCE RLS apply. Views grant no record access. Published view runtime is `GET .../applications/{applicationId}/views/{viewId}/runtime`. Draft view HTTP APIs persist format-version-1 JSON on `views_view`. Studio preview uses synthetic sample rows and does not read live records. |
| saved_filters | owner, entity, schema version, format version, canonical query | Implemented as `records_savedfilter`: owner-scoped format-version-1 query JSON, unique owner/name per entity, same-tenant composite FKs and FORCE RLS. Load revalidates the current schema and field permissions. The filter grants no extra record access. |
| rules, rule_versions, formulas | stable rule ID, version, typed AST | Validated before publication; formulas later |
| workflows, workflow_versions | entity, version, definition + pinned rule refs | Immutable graph |
| workflow_states, workflow_transitions | version, state/transition IDs, guards and assignment | Derived normalized representation if needed; snapshot canonical |
| workflow_instances | record, pinned workflow/schema version, state, status, version | One active instance per record/workflow |
| workflow_tasks | instance, assigned user/role, status, due, completion actor | State/task consistency enforced transactionally |
| workflow_events | instance, event sequence, transition, actor, comments | Append-only; unique sequence |
| idempotency_receipts | actor, route/operation, key, request hash, outcome, expiry | Implemented as `records_idempotencyreceipt`: tenant, actor, `record.create` operation, key, request hash, resource type/id and 7-day expiry, with FORCE RLS. Unique `(organization, actor, operation, key)`. Receipts store the created record ID; replay re-renders the current authorized record. |
| outbox_events, automation_runs | event ID, payload ref, lease, attempts, delivery status | Stable dedupe keys and bounded retries |
| notifications, notification_deliveries | recipient, event/action key, safe message, outcome | Recipient membership checked; unique delivery keys |
| files, record_attachments | object key, checksum, size/type, scan status; record/field link | Implemented as `files_storedfile` and `files_recordattachment`: tenant, uploader, generated object key, filename, content type, `standard`/`sensitive` classification, size, checksum, lifecycle status, scan status, retention time and deletion time. Attachments link a same-tenant record, attachment field and ready file. Composite same-tenant FKs and FORCE RLS apply. Upload initiation creates a pending metadata row and generated object key. The client writes object bytes to private storage. Finalize verifies size and content, stores the checksum, quarantines the file and scans it. Clean scans mark the file ready. Failed scans leave it quarantined. Linking stores a `files_recordattachment` row for a ready file on a live record attachment field and does not write attachment IDs into record JSONB. Soft-deleted records cannot receive new links. Unlink removes the row and leaves the file for later cleanup. Download authorization uses the stored object key only after tenant, record-scope and field checks. Signed downloads stay on the object-storage origin and set allowlisted content types with `attachment` disposition. Pending uploads expire after `PENDING_UPLOAD_TTL_SECONDS`. Unattached ready files and rejected files expire after their retention settings. Cleanup marks those rows deleted, removes objects, deletes orphan keys under the tenant prefix, and quota ignores deleted rows. Soft-deleted records keep attachments until later purge. |
| import_jobs, import_errors, export_jobs | actor, schema version, state, counters, manifest, expires_at | Tenant/actor scoped; checkpoints and expiry. Parser limits and mapping rules are defined. Implemented preview staging is `records_importpreview`: actor-owned CSV/XLSX headers and rows, optional format-version-1 mapping, pinned schema version, 24-hour expiry, composite same-tenant FKs and FORCE RLS. Preview never writes records. Implemented commit jobs are `records_importjob`: actor-owned status, batch checkpoint, counters, created-record IDs, idempotency key/hash, 24-hour expiry, composite same-tenant FKs and FORCE RLS. Failed or cancelled jobs compensate created records. Error reports are generated from the actor-owned preview without a separate error table. Implemented export artifacts are `records_exportartifact`: actor-owned request snapshot, row count, succeeded/expired status, `EXPORT_ARTIFACT_TTL_SECONDS` expiry, composite same-tenant FKs and FORCE RLS. Download regenerates CSV under current grants. `manage.py cleanup_exports` deletes expired rows. |
| plans, subscriptions, invoices, payment_events, usage_metrics | plan limits; period/status; provider event ID; usage reservations | Global plan definitions; tenant subscriptions; deduped verified payment events |
| audit_logs, configuration_changes | actor, action, resource ID, safe delta, correlation ID, time | Implemented as `audit_auditevent`: tenant, actor, target, event, time, request ID, redacted before/after and reason. Runtime role can SELECT and INSERT only. Model updates/deletes are rejected. `GET /organizations/{id}/audit-events` requires `audit.read` and reapplies redaction. |
| data_retention_policies, deletion_requests, support_grants | scope, retention, state, reason, approval/expiry | Implemented as `policy_supportgrant`: tenant, operator, requester, approver, reason, `members`/`records` scope, pending/active/revoked/expired, 5–120 minute duration and expiry. FORCE RLS. One open grant per organization and operator. Approval does not create membership. |

Tables for general automation, integrations/webhooks, custom reports and marketplace are later additions. Full column types, constraints, Django models and migrations will be finalized during E03/E04 and relevant implementation tasks. The list is not a requirement to pre-create empty tables.

## 4. Tenant-aware record schema

Trace: E03-05. Illustrative DDL only; not a runnable full schema. Django migrations plus explicit SQL implement the real objects. Every tenant-owned table uses the same composite-key pattern.

Required tenant constraints:
- `organization_id` is non-null on every tenant-owned row.
- Referenced tenant resources expose `UNIQUE (organization_id, id)` and, where needed, `UNIQUE (organization_id, entity_id, id)`.
- Child rows use composite foreign keys that include `organization_id`. A same-UUID row in another tenant cannot satisfy the FK.
- Runtime role is not table owner and has no `BYPASSRLS`. See section 6.

```sql
CREATE TABLE entities (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES organizations(id),
    application_id uuid NOT NULL,
    UNIQUE (organization_id, id),
    UNIQUE (organization_id, application_id, id),
    FOREIGN KEY (organization_id, application_id)
        REFERENCES applications (organization_id, id)
);
CREATE TABLE entity_versions (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL,
    entity_id uuid NOT NULL,
    version_no integer NOT NULL CHECK (version_no > 0),
    schema_json jsonb NOT NULL CHECK (jsonb_typeof(schema_json) = 'object'),
    FOREIGN KEY (organization_id, entity_id)
        REFERENCES entities (organization_id, id),
    UNIQUE (organization_id, entity_id, id),
    UNIQUE (organization_id, entity_id, version_no)
);
CREATE TABLE entity_records (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL,
    entity_id uuid NOT NULL,
    schema_version_id uuid NOT NULL,
    data jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(data) = 'object'),
    record_version bigint NOT NULL DEFAULT 1 CHECK (record_version > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    FOREIGN KEY (organization_id, entity_id, schema_version_id)
        REFERENCES entity_versions (organization_id, entity_id, id),
    UNIQUE (organization_id, id),
    UNIQUE (organization_id, entity_id, id)
);
CREATE INDEX records_active_idx ON entity_records (organization_id, entity_id, id)
    WHERE deleted_at IS NULL;
CREATE TABLE record_links (
    organization_id uuid NOT NULL,
    source_record_id uuid NOT NULL,
    source_entity_id uuid NOT NULL,
    source_field_id uuid NOT NULL,
    relationship_id uuid NOT NULL,
    target_record_id uuid NOT NULL,
    target_entity_id uuid NOT NULL,
    PRIMARY KEY (organization_id, source_record_id, source_field_id, target_record_id),
    FOREIGN KEY (organization_id, source_entity_id, source_record_id)
        REFERENCES entity_records (organization_id, entity_id, id),
    FOREIGN KEY (organization_id, target_entity_id, target_record_id)
        REFERENCES entity_records (organization_id, entity_id, id)
);
CREATE TABLE record_unique_values (
    organization_id uuid NOT NULL,
    entity_id uuid NOT NULL,
    field_id uuid NOT NULL,
    canonical_value text NOT NULL,
    record_id uuid NOT NULL,
    PRIMARY KEY (organization_id, entity_id, field_id, canonical_value),
    FOREIGN KEY (organization_id, entity_id, record_id)
        REFERENCES entity_records (organization_id, entity_id, id)
);
CREATE TABLE record_sequences (
    organization_id uuid NOT NULL,
    entity_id uuid NOT NULL,
    field_id uuid NOT NULL,
    next_value bigint NOT NULL CHECK (next_value > 0),
    PRIMARY KEY (organization_id, entity_id, field_id)
);
CREATE TABLE record_revisions (
    organization_id uuid NOT NULL,
    record_id uuid NOT NULL,
    entity_id uuid NOT NULL,
    record_version bigint NOT NULL CHECK (record_version > 0),
    schema_version_id uuid NOT NULL,
    snapshot jsonb NOT NULL CHECK (jsonb_typeof(snapshot) = 'object'),
    actor_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (organization_id, record_id, record_version),
    FOREIGN KEY (organization_id, entity_id, record_id)
        REFERENCES entity_records (organization_id, entity_id, id)
);
```

Relationship rows must also check that `source_field_id` / `relationship_id` belong to the source entity and that `target_entity_id` matches the configured target. That check is application-enforced and, where practical, backed by additional FKs to metadata tables. Cross-application or cross-tenant targets are rejected.

### 4.1 Unique values

- Uniqueness is enforced by `record_unique_values`, not by scanning JSONB. Implemented reservation writes live in `records.unique.sync_record_unique_values`.
- Only non-null, non-missing values reserve a key. Empty string reserves only if the field schema treats blank as a value; required text rejects blank before reservation. Optional blank text is stored and does not reserve.
- Text default normalization: trim only, case-sensitive. Other normalization must be explicit in field metadata and frozen for that schema version.
- Decimal/currency canonical form uses the field scale, for example `60000.00`. Record JSONB stores those strings. Server calculations use `Decimal` and revalidate scale, precision and range.
- Option and lookup uniqueness uses UUID canonical text.
- Canonical values longer than the configured bound are rejected, or hashed only with a collision-safe reviewed alternative. Silent truncation is forbidden.
- Soft delete releases the active reservation in the same transaction. Restore reacquires it and fails with `UNIQUE_CONFLICT` if another active record holds the value. Restore is E10-14.
- Auto-number values are unique per tenant/entity/field and are never reused. Allocation locks `records_recordsequence` and never uses `MAX()+1`.

### 4.2 Revision history

Each successful create/update/delete appends a `records_recordrevision` row for the new `record_version`. Restore remains E10-14. Revisions are append-only for the runtime role. The snapshot stores historical field values and link IDs needed to reconstruct the record; it does not grant later readers extra field access. History APIs re-apply current field masks. Existing records were backfilled at their current version. Retention of raw historical values remains a privacy decision (section 9).

## 5. JSONB value contract

Trace: E03-05.

```json
{
  "2b9caad7-0001-4000-8000-000000000001": "Office equipment",
  "2b9caad7-0001-4000-8000-000000000002": 5,
  "2b9caad7-0001-4000-8000-000000000003": "60000.00",
  "2b9caad7-0001-4000-8000-000000000004": "2027-01-15"
}
```

Keys are immutable field UUIDs. Unknown keys are rejected on write by `records.validation.validate_record_write`. Generic CRUD services persist those canonical payloads. |

| Field type | JSONB storage | Notes |
|---|---|---|
| Text, multiline, email, URL, phone | JSON string | Max length from schema; default text max 200 for purchase item name. Metadata defaults: text 200 (cap 500), multiline 5000 (cap 20000), email 254, URL 2048, phone 32. Values must be strings; configured trim is the only allowed text canonicalization. |
| Integer | JSON integer | Reject floats, numeric strings and booleans. Values stay within ±(2^53−1). Optional `minValue`/`maxValue`. |
| Decimal, currency, percentage | Canonical decimal string | Never JSON number. Scale padding is allowed; excess scale is rejected. Defaults: decimal/currency precision 18 scale 2; percentage precision 7 scale 2; currency `INR`. |
| Boolean | JSON boolean | Reject strings, integers and other truthy values |
| Date | `YYYY-MM-DD` string | Date-only; no timezone conversion. Optional `minDate`/`maxDate`. |
| Time | `HH:MM:SS` string | No date component and no timezone. Optional `minTime`/`maxTime`. |
| Datetime | UTC RFC 3339 string | Store/compare in UTC. Offset input canonicalizes to UTC. Tenant timezone is display-only. Optional `minDateTime`/`maxDateTime`. |
| Choice / radio | Option UUID string | Label is display-only. IDs stay stable after rename or archive. Stored record values keep historical option UUIDs; new writes require active option IDs |
| Multi-select | Array of unique option UUID strings | Empty array is distinct from missing/null |
| User lookup / record lookup | Not stored as authority in JSONB | Canonical association in `record_links`; API assembles authorized IDs. Draft metadata stores user lookups with empty configuration and record lookups with `targetEntityId` for an active same-application entity. |
| Attachment | Not stored as authority in JSONB | `record_attachments`. Field metadata stores `kind` `file`/`image`, `allowedTypes` from the file-service PDF/PNG/JPEG set, `maxFiles` 1–20 and `maxFileBytes` up to `MAX_UPLOAD_BYTES`. Defaults, unique and searchable are rejected. HTTP list/link/unlink writes those rows and does not put attachment IDs in JSONB. |
| Auto-number | Canonical string in JSONB plus sequence/unique rows | Server assigned; client input rejected. Metadata requires read-only unique fields with optional `prefix` and `pad`. |
| Workflow status and audit metadata | Relational / derived | Direct PATCH rejected. Metadata types `record_id`, `created_at`, `updated_at`, `created_by`, `updated_by` and `workflow_status` are read-only and reject client defaults. |

Missing key, JSON `null`, empty string and empty list are distinct. Required means the value is present and not null, and not blank where the type requires a non-blank value. No arbitrary nested objects in scalar fields. Reads interpret stored values through the record's `schema_version_id`. Writes require the current published `schemaVersionId`, revalidate against that published schema, retain values for fields that left the current snapshot, and pin the record to the write schema on success.

## 6. RLS and tenant-safe queries

```sql
-- illustrative policy; apply a reviewed policy to every tenant-owned table
ALTER TABLE entity_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE entity_records FORCE ROW LEVEL SECURITY;
CREATE POLICY entity_records_tenant ON entity_records
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
-- inside an explicit transaction after validating actor and membership:
SELECT set_config('app.tenant_id', :validated_org_uuid, true);
```

The last line is parameterized pseudocode. Runtime role `businessos_app` is not table owner/superuser and has no BYPASSRLS; migrations still run as the owner role. The API process connects as the runtime role. Request middleware opens a transaction and sets `app.user_id`; membership validation then sets `app.tenant_id`. Both settings use `set_config(..., true)` and are cleared at the end of the request. Missing tenant context yields no rows and rejects writes. Invalid context errors safely. RLS isolates tenants, not all record or field privileges: service-level policy remains required. Membership discovery uses `app.user_id` so a user can list only their own memberships; tenant-owned workspace and invitation rows require `app.tenant_id`. Invitation accept uses the reviewed `tenancy_lookup_invitation_for_accept` security-definer function, then binds the invitation organization before updating rows. Background import recovery lists queued organization UUIDs through `records_queued_import_job_organizations()`, then rebinds each tenant before reading jobs. File and export cleanup list organization UUIDs through `tenancy_worker_organization_ids()` and rebind each tenant before deleting. Those functions return IDs only. Operator cross-tenant metadata uses restricted control-plane views/services. Test actual runtime roles, pooled connection reuse, bulk jobs and joins. Verify RLS on all tenant-owned tables via a catalog test.

## 7. Index and query strategy

Trace: E03-06. Query AST, operators, coercion and limits are specified in [system design](SYSTEM_DESIGN.md) section 5. Implemented AST parsing lives in `records.query_ast` with the shared fixture `contracts/query-ast.v1.json`. Request validation lives in `records.query_request`. Compilation lives in `records.query_compile` and uses parameterized ORM/JSONB lookups. This section specifies persistence indexes and the E12-09 query-index evidence.

Baseline indexes, created with the first record schema:
- Active records: `(organization_id, entity_id, id) WHERE deleted_at IS NULL`
- Record lookup: `(organization_id, id)` unique already required
- Links by source: `(organization_id, source_record_id, source_field_id)`
- Links by target: `(organization_id, target_record_id)`
- Unique reservations: primary key `(organization_id, entity_id, field_id, canonical_value)`
- Revisions: primary key `(organization_id, record_id, record_version)`
- Membership: `(organization_id, user_id)` unique active membership
- Workflow inbox: `(organization_id, assignee_id, status, created_at, id)`
- Outbox ready/lease: `(status, available_at, id)` plus tenant where jobs are listed
- Audit: `(organization_id, resource_id, created_at)`

Dynamic JSONB filters do not get a blanket index per field. Add a selective typed expression index only after `EXPLAIN (ANALYZE, BUFFERS)` on authorized synthetic fixtures shows a real plan need. GIN may help containment; range and sort usually need typed expression indexes. Casts used in indexes must match the JSONB contract and remain valid for historical schema versions, or the query compiler must refuse the predicate.

E12-09 evidence used a synthetic 4,000-row tenant entity. Unindexed title equality scanned `records_active_idx` and removed 3,980 rows (3.245 ms, 4,013 buffer hits). After a JSONB expression index on `(organization_id, entity_id, (data -> fieldId))`, the same equality used that index (0.264 ms, 22 buffer hits). Title sort without an index read all 4,000 rows and heapsorted (3.302 ms); a text expression index on `(data ->> fieldId)` reduced that page to 0.122 ms. A no-match `contains` used a `pg_trgm` GIN index (0.775 ms) instead of scanning 4,000 rows. Own-scope listing with mixed creators used `records_own_active_idx` as an index-only scan (0.037 ms, 3 buffer hits). A selective currency `gte` still preferred an organization index under default planner estimates at 4,000 rows (4.127 ms); forcing the matching `numeric(38,10)` expression index returned the same 5 rows in 0.103 ms and 12 buffer hits. Blanket `jsonb_path_ops` GIN on `data` was unused by the compiled equality, contains, range and sort queries and was not kept. `records_own_active_idx` is `(organization_id, entity_id, created_by_id, id) WHERE deleted_at IS NULL`. Fields with `indexed=true` get type-matched expression indexes through `records_sync_field_query_indexes`; archive or `indexed=false` drops those indexes.

Query execution is always tenant-scoped first, then record-scope, then filter/sort. Bound AST depth/nodes, page size, sort count, search length and statement time. Counts and sorts on unreadable fields are denied so they cannot leak values. Saved filters store the canonical query for one owner and revalidate it before execution. Local 10,000-row library p95 evidence is in [QUERY_BENCHMARK.md](QUERY_BENCHMARK.md). Avoid speculative search services.

## 8. Write integrity, locks and migrations

Trace: E03-08 and E03-09.

### 8.1 Lock order

Acquire locks in this order, skipping unused classes:
1. Organization quota / entitlement reservation, when the command consumes quota
2. Application or entity maintenance lock, when publishing, migrating or writing records
3. Idempotency receipt for replay-sensitive commands
4. Record row
5. Workflow instance
6. Workflow task
7. Sequence row for auto-number fields, ordered by `field_id`
8. Unique-reservation and link rows, ordered by `(field_id, canonical_value)` or `(source_field_id, target_record_id)`

Do not lock later classes and then earlier ones. Network calls stay outside the transaction. Deadlock retries are allowed only for replay-safe commands with a bounded attempt count.

### 8.2 Write path

Create/update validates membership, policy, schema version and expected `record_version`; assigns server fields; validates the complete merged record; inserts or updates the record row; writes links and unique reservations; increments `record_version`; appends revision, audit and outbox. The new record row is inserted before unique/link rows that reference it. Delete of a referenced record defaults to restrict. Soft delete sets `deleted_at`, releases unique reservations, and keeps history. Restore revalidates the stored writable payload and lookup targets, then clears `deleted_at` only after uniqueness and relationship checks succeed. Soft-deleted rows are retained; automatic record purge is disabled until customer-approved retention exists. Tenant purge remains the offboarding sequence.

Auto-number: lock `record_sequences`, allocate `next_value`, increment, write the formatted value, reserve uniqueness. Implemented in `records.sequences.allocate_auto_numbers`. Never use `MAX()+1`. Allocate inside the same record transaction so a rolled-back create does not consume a number. Numbers that were successfully committed are never reused. Gaps remain possible if a later operational repair skips a value; they are acceptable.

### 8.3 Compatibility classes

Implemented classification is `GET /organizations/{organizationId}/applications/{applicationId}/schema-changes`. The report maps the table below to `compatible`, `migration_required` (Incompatible) and `blocked`. Dry-run previews persist in `applications_schemamigrationpreview` with FORCE RLS. Direct publish refuses incompatible drafts. Approved execution re-scans and publishes in one transaction.

| Change | Class | Runtime behavior |
|---|---|---|
| Label, help text, layout, view column order | Compatible | Publish new snapshot; stored values unchanged |
| Add optional field or option | Compatible | Old records remain valid; new field is missing until written |
| Rename field label | Compatible | Field ID unchanged; history preserved |
| Archive unused optional field | Compatible if no live dependency | Historical values remain readable via pinned schema |
| Add required field, unique constraint, or tighter validation | Incompatible | Dry-run + backfill/migration required before publish |
| Change type, precision, scale, or cardinality | Incompatible | Reviewed transformation; reject unsafe casts |
| Change relationship target or delete policy | Incompatible | Revalidate all links |
| Remove/archive field used by form, rule, view, workflow or uniqueness | Blocked until dependencies are updated | T12 |
| Destructive change affecting active workflow instances | Blocked | Instances keep pinned versions |

### 8.4 Dry-run, execute, recover

Dry-run is read-only. It reports affected record count, rows that would fail the new schema, unique collisions, broken links, and active workflow dependencies.

Compatible publish does not rewrite records. Runtime reads old records through their stored `schema_version_id` and presents them with current labels where IDs still exist. `GET /organizations/{organizationId}/entities/{entityId}/schema` returns the current published snapshot; `schemaVersionId` selects a pinned historical snapshot. Archived field values remain on stored payloads and survive later writes. During transactional migration, readers observe the last committed published pointer and each record's stored schema version. Successful migration pins live records to the newly published schema.

Incompatible MVP migration:
1. Take or verify a recoverable backup.
2. Acquire entity maintenance lock; block writes; keep the previous published snapshot or a read-only maintenance state.
3. Execute bounded batches with checkpoints in staging or in-place only after the dry-run is approved.
4. Rebuild unique reservations and links; verify counts, FK integrity and sample reads.
5. Publish the new application pointer only after reconciliation succeeds.
6. Release maintenance lock.

If a batch fails, leave the published pointer unchanged, keep checkpoints, and resume or restore. Do not blindly reverse a published snapshot after data has been transformed. Current MVP execution is transactional, so a failed execute rolls back to the previous published pointer. `GET .../migrations/history` records the actor, progress, failure and reconciliation counts. `GET .../migrations/recovery` reports pointer, schema-pin and unique-reservation consistency without record IDs. Irreversible transforms are type conversion, precision/scale tightening, relationship target changes and unique enforcement; recover those through verified restore. Local restore verification is [MIGRATION_RECOVERY.md](MIGRATION_RECOVERY.md). Historical records remain interpretable because each record keeps `schema_version_id`, archived option IDs remain in old snapshots, and revisions are append-only. Active workflow instances continue on pinned workflow/schema versions; publication that would invalidate those pins is rejected.

Test interruption, concurrent writes during migration, and restore/reconcile before any real data.

## 9. Retention and restore

Define customer-approved retention for records, soft deletes, audit, jobs, outputs, objects, receipts and backups; do not hardcode legal periods before review. Purge tenant data by dependency order with authorized deletion request, active-job cancellation and reconciliation. The staged sequence is defined in [tenant offboarding](TENANT_OFFBOARDING.md). Close and reopen change status only. Backups expire on their own documented schedule; prevent reactivation of purged tenant after restore. Restore DB and object manifest at compatible points; verify FKs, record schemas, workflow state/tasks, unique values, tenant permissions and object checksums. See deployment and security runbooks.
