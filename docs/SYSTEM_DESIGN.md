# System Design Document — BusinessOS

**Version:** 0.4 • **Status:** engineering baseline; ADR-001 through ADR-009 accepted 2026-12-30 • **Trace:** E03, E05–E19, E21–E23. [PRD](PRD.md) defines enabled release scope; [ADRs](adr/README.md) record accepted decisions. Design contracts below refine the master plan.

US-03-01 evidence is in sections 1–4. US-03-02 evidence is in sections 5–6 and 11 plus [DATABASE_DESIGN](DATABASE_DESIGN.md) and [SECURITY](SECURITY.md) section 2. US-03-03 evidence is in section 8, section 12, [API_SPECIFICATION](API_SPECIFICATION.md), [SECURITY](SECURITY.md) section 3 and the ADR index. Accepted architecture is not implemented product functionality.

## 1. Architecture context and containers

Trace: E03-01.

### 1.1 System context

External actors and systems that interact with BusinessOS. The browser never talks to PostgreSQL, object storage, or workers.

```mermaid
flowchart LR
    Owner[Organization owner]
    Builder[Builder / implementer]
    Requester[Requester]
    Approver[Manager / finance approver]
    Auditor[Auditor]
    Operator[Platform operator]
    Email[Email / notification provider]
    Pay[Payment provider - disabled unless enabled]
    Scan[Malware scanner - when files enabled]

    BOS[BusinessOS]

    Owner --> BOS
    Builder --> BOS
    Requester --> BOS
    Approver --> BOS
    Auditor --> BOS
    Operator --> BOS
    BOS --> Email
    BOS -.-> Pay
    BOS -.-> Scan
```

Trust boundaries: untrusted browser; same-origin gateway; API process; PostgreSQL; private object storage; worker process; external providers; operator control plane. Frontend controls are presentation only.

### 1.2 Container diagram

Logical containers required by E03-01. Studio, Runtime and Admin are separate UI surfaces. They ship in one Next.js application for the assisted MVP. The API is one Django modular monolith. Redis/Celery remain optional until delivery needs justify them; the durable outbox in PostgreSQL is the source of truth ([ADR-007](adr/0007-durable-events.md), [ADR-008](adr/0008-infrastructure-and-scope.md)). The [master plan](MASTER_PLAN.md) architecture overview still shows Redis; that overview is compatible because Redis/Celery may be deferred.

```mermaid
flowchart TB
    subgraph Actors
        TenantUsers[Tenant users]
        PlatOps[Platform operator]
    end

    GW[Same-origin gateway / TLS reverse proxy]

    subgraph Web["Next.js web application"]
        Studio[Studio - draft configuration]
        Runtime[Runtime - published applications]
        AdminUI[Admin - operator console]
    end

    API[Django REST API modular monolith]
    DB[(PostgreSQL)]
    Store[(Private object storage)]
    Worker[Outbox dispatcher / workers]
    Queue[(Redis queue/cache - optional)]
    Email[Email / notification provider]

    TenantUsers --> GW
    PlatOps --> GW
    GW --> Studio
    GW --> Runtime
    GW --> AdminUI
    GW --> API
    Studio --> API
    Runtime --> API
    AdminUI --> API
    API --> DB
    API --> Store
    Worker --> DB
    Worker --> Store
    Worker --> Email
    Worker -.-> Queue
    API -.-> Queue
```

| Container | Responsibility | Must not |
|---|---|---|
| Same-origin gateway | TLS termination, host/origin routing of web and `/api/v1` | Authorize tenant data; terminate into a public database |
| Studio | Edit drafts, validate, preview, publish, version history | Read production records by default; mutate published snapshots |
| Runtime | Render published manifests, forms, grids, inbox, record history | Load unpublished drafts; treat hidden UI as authorization |
| Admin | Operator metadata, jobs, support-grant lifecycle | Implicit production record access; tenant-user session reuse as operator |
| Django REST API | Authenticate, resolve tenant context, authorize, validate, persist | Trust client tenant ID or role; embed purchase-specific engine rules |
| PostgreSQL | Relational invariants, JSONB values, outbox, audit | Be reachable from the browser |
| Private object storage | Tenant-bound private objects | Public listing or unsigned durable URLs. Local/CI use a SeaweedFS emulator with environment-specific private buckets. Production provider remains open. |
| Workers | Lease committed outbox rows, deliver side effects, reconstruct tenant context | Hold DB locks during provider I/O; run without tenant context |
| Redis/Celery | Optional later broker/cache | Replace the durable outbox |

Deployable topology for the assisted MVP: one web process, one API process, one worker process, one PostgreSQL database, private object storage, and the gateway. Local and CI topology is specified later in E04; no executable deployment files exist yet.

### 1.3 Request and worker paths

1. Browser calls same-origin web or `/api/v1` with session cookies.
2. API authenticates the session, validates membership, builds tenant context, then calls module services.
3. Services persist business changes, audit and outbox rows in one PostgreSQL transaction.
4. After commit, workers claim outbox rows, revalidate tenant and authority, and call providers.
5. Studio and Runtime both use the API. Runtime resolves published versions; Studio edits drafts.

## 2. Module contracts

Trace: E03-02.

HTTP controllers deserialize input, resolve authenticated tenant context, call application services, and map structured errors. UI components render server-authorized state. Business invariants live in server-side services. Controllers, serializers used only as transport adapters, and UI code must not own workflow transitions, uniqueness, publication, quota, or authorization decisions.

### 2.1 Ownership and service APIs

| Module | Owns | Service API (in-process) | Depends on |
|---|---|---|---|
| Identity | Accounts, sessions, verification, MFA | `authenticate`, `issue/revoke session`, `require actor` | none of tenancy/policy |
| Tenancy | Organizations, workspaces, memberships, invitations | `provision organization`, `resolve membership`, `validate tenant selector` | Identity |
| Policy | Roles, grants, record scope, field masks | `authorize action`, `record predicate`, `field mask` | Identity, Tenancy |
| Applications | Drafts, published snapshot, navigation, template install | `save draft`, `validate`, `publish`, `resolve runtime manifest` | Metadata, Policy, Audit, Jobs/outbox |
| Metadata | Entities, stable fields, options, schema revisions, dependency graph | `read typed schema`, `compatibility plan`, `dependency scan` | Policy; application ID is stored ownership, not a service cycle |
| Records | Record CRUD, links, unique reservations, numbering, revisions | `create/update/delete/restore record` | Policy, Metadata, Rules, Billing quotas, Audit, Jobs/outbox |
| Queries | Typed AST compiler, sort/search/page | `execute authorized query` | Records, Policy, Metadata |
| Rules | AST validation/evaluation and form rules | `validate AST`, `evaluate` (pure) | Metadata schema contract |
| Workflows | Definitions, pinned instances, tasks, transition history | `transition` (canonical), `complete/reassign task` | Records, Rules, Policy, Audit, Jobs/outbox |
| Files | Object lifecycle, scan state, attachment references | `allocate/finalize/download`, `attach/unlink` | Policy, Records. Metadata tables `files_storedfile` and `files_recordattachment` exist with tenant, uploader, classification, size, checksum, status, scan status and retention. Upload initiation allocates a pending row and a private PUT URL. Finalize verifies object existence, size and bytes, then quarantines and scans. Attachment fields declare kind, allowed types and size/count limits against the same file-service types and `MAX_UPLOAD_BYTES`. Authorized record attachment list/link/unlink HTTP exists. Authorized metadata and short-lived signed download URLs exist on the object-storage origin with allowlisted content types and `attachment` disposition. Issued URLs remain valid until the 60-second default expiry. `cleanup_files` deletes expired unattached files and orphan objects, then quota counts only non-deleted rows. |
| Jobs/outbox | Durable events, leases, attempts | `append event`, `lease`, `record attempt` | explicit tenant context |
| Notifications | In-app/email templates and delivery | `enqueue notification`, `deliver` | Jobs/outbox, Policy |
| Import/export | Job staging, validation, results | `preview/commit import`, `export` | Records, Queries, Files, Policy. CSV/XLSX format, size/row caps, mapping and cell parsing live in `records.import_format` with `contracts/import-format.v1.json`. Actor-owned import preview HTTP stages a parsed table and header-to-field mapping without creating records. Mapped preview validates each row through the record write path and reports row errors plus unique duplicate candidates. Pilot policy is create-only, all-or-nothing, unique collisions rejected, and later commit requires `Idempotency-Key` (`contracts/import-policy.v1.json`). Commit stores `records_importjob`, processes bounded batches with reconstructed tenant context, and exposes durable progress and cancellation. Failed or cancelled jobs compensate created records. Downloadable CSV error reports neutralize formula-like cells. Record export is `POST .../entities/{entityId}/records/export`: selected, filtered or all permitted rows, query service scope, field masks, `EXPORT_MAX_ROWS` cap, and neutralized CSV cells. Numeric export cells keep documented decimal signs. Export creates an actor-owned artifact that expires and regenerates CSV on download under current grants. Owner organization export keeps reauthentication and `organization.export`, then adds masked records, schema versions, file metadata and attachments only for current grants. Owner administration alone leaves those sections empty. |
| Billing | Subscriptions, entitlements, quotas, payment events | `effective entitlement`, `reserve quota` | Tenancy, Audit |
| Audit | Redacted append-only business/security events | `append`, `authorized read` | Identity; tenant when tenant-owned |
| Admin | Operations and support grant lifecycle | `suspend tenant`, `grant support access` | module APIs only |

### 2.2 Dependency directions

Allowed direction is downward or sideways through the listed APIs. Cycles are avoided by putting orchestration in application services and keeping contracts separate from implementations.

```mermaid
flowchart TB
    HTTP[HTTP controllers / UI]
    Identity[Identity]
    Tenancy[Tenancy]
    Policy[Policy]
    Billing[Billing]
    Metadata[Metadata]
    Applications[Applications]
    Rules[Rules]
    Records[Records]
    Queries[Queries]
    Workflows[Workflows]
    Files[Files]
    Jobs[Jobs / outbox]
    Notify[Notifications]
    IO[Import / export]
    Audit[Audit]
    Admin[Admin]

    HTTP --> Identity
    HTTP --> Tenancy
    HTTP --> Applications
    HTTP --> Records
    HTTP --> Queries
    HTTP --> Workflows
    HTTP --> Files
    HTTP --> Admin
    Tenancy --> Identity
    Policy --> Identity
    Policy --> Tenancy
    Billing --> Tenancy
    Applications --> Metadata
    Applications --> Policy
    Metadata --> Policy
    Rules --> Metadata
    Records --> Policy
    Records --> Metadata
    Records --> Rules
    Records --> Billing
    Queries --> Records
    Queries --> Policy
    Workflows --> Records
    Workflows --> Rules
    Workflows --> Policy
    Files --> Records
    Files --> Policy
    IO --> Records
    IO --> Queries
    IO --> Files
    Notify --> Jobs
    Applications --> Audit
    Records --> Audit
    Workflows --> Audit
    Applications --> Jobs
    Records --> Jobs
    Workflows --> Jobs
    Admin --> Tenancy
    Admin --> Jobs
    Admin --> Billing
```

Forbidden:
- Identity deciding tenant membership or record access.
- Policy reading raw record JSONB except through authorized record/query services.
- Rules executing writes, network calls, or `eval`.
- Queries, exports, notifications or files bypassing Policy.
- Workflow status changes through record PATCH.
- Admin reading production records without a time-limited audited support grant.
- Cross-module ORM access to another module's tables except through that module's service API.
- Internal HTTP calls between modules inside one request.

ORM models remain module-owned. Record writes and transitions may coordinate multiple modules inside one database transaction.

## 3. Identity, tenant context and ownership

Trace: E03-03. Accepted decision, aligned with [ADR-002](adr/0002-tenancy.md).

### 3.1 Session and tenant context

Proposed MVP: same-origin web/API behind a gateway; Django-backed revocable sessions using secure HttpOnly cookies and CSRF protection. Avoid storing authentication tokens in browser localStorage. Verify active membership per tenant request. For APIs without tenant ID in path, use `X-Organization-Id` as a selector only, validated against session and resource. Path tenant must agree with selector when both supplied. Context contains actor, organization, workspace when relevant, correlation ID, membership and policy version. All tenant repositories require that context explicitly; missing context fails closed.

Before queries in a transaction, set the validated tenant context using transaction-local DB settings with RLS. Reset by transaction completion; never rely on a connection-level setting in a pool. Workers reconstruct the context from persisted job identity and tenant; user-initiated jobs revalidate permissions at execution and delivery. Cache keys include tenant + user/policy version + published metadata version as applicable; clear client queries when switching tenant. See [SECURITY](SECURITY.md).

### 3.2 Organization versus workspace

| Object | Role | Pilot rule |
|---|---|---|
| Organization | Isolation, billing, membership, policy and data-ownership boundary | Every tenant-owned row carries non-null `organization_id`. Client-supplied organization IDs are selectors only. |
| Workspace | Organizational grouping of applications inside one organization | P0: exactly one default workspace, created with the organization. Multiple workspaces and workspace memberships are P1 (E27). |
| Application | Configured product surface owned by one workspace and therefore one organization | Draft and published versions cannot move across organizations. |
| Entity | Schema owned by one application in the MVP | App-local. Records, fields, forms, views, rules and workflows inherit that application's tenant. |

Proposed MVP decisions:
- Organization is the security and persistence isolation boundary. Workspace is not a second tenant.
- Users belong to organizations through memberships. They do not receive a separate workspace security context in the pilot.
- Creating an organization transactionally creates its default workspace and initial owner membership.
- Workspace IDs may appear in application ownership for later multi-workspace support, but authorization still resolves through organization membership and grants.
- Cross-organization workspace sharing is forbidden.

### 3.3 Entity sharing across applications

MVP: entities cannot be shared across applications. Lookups and relationships stay inside the same application and the same organization. Template install remaps IDs into the target tenant and application.

Later, shared entities would require an explicit cross-application design: ownership, publication coupling, permission intersection, query authorization, and migration impact. That work is P1 (G28 / E27 / E29) and stays disabled until designed and tested. No implicit reuse of another application's entity ID is allowed.

## 4. Metadata identities, versions and publication

Trace: E03-04. Aligned with accepted [ADR-004](adr/0004-publication-and-migrations.md).

### 4.1 Identity rules

- Logical object IDs are stable UUIDs. They are never reused after archive.
- Version/snapshot IDs are distinct immutable UUIDs.
- Human labels, aliases and layout order may change without changing stored field IDs.
- Runtime record JSONB keys are field UUIDs, not labels.
- Published snapshots are immutable. Corrections create a new version; they do not rewrite history.
- Drafts are isolated from published runtime. An application draft has an incrementing `draftRevision`.
- Mutable permission grants and subscription entitlements are evaluated at action time, not frozen as authorization in an old snapshot.
- IDs in examples below are illustrative aliases; storage uses UUIDs.

### 4.2 Version model by configuration type

| Configuration | Logical ID | Version / snapshot ID | Draft mutability | Published behavior | Runtime resolution |
|---|---|---|---|---|---|
| Application | `applicationId` | `applicationVersionId` | Draft revision increments on save | Immutable manifest, checksum, publisher, time; active pointer moves atomically | Runtime loads the active published version only |
| Entity | `entityId` | `entityVersionId` | Draft schema edits stay off the live pointer | Immutable schema JSON and sequence | Records store the schema version used to validate them |
| Field | `fieldId` | Descriptor inside `entityVersionId`; field ID itself is not versioned | Label/help/layout-compatible edits allowed in draft | Type, required, unique and option identity frozen per entity version | JSONB keyed by `fieldId`; historical versions remain interpretable |
| Field option | `optionId` | Lives in the entity version | New options may be added; removal archives, does not recycle IDs | Removed options remain readable on old records | Stored option UUID, never display label |
| Form | `formId` | `formVersionId` | Draft layout/rules editable | Immutable layout and rule references | Runtime uses the form version pinned by the application snapshot |
| View | `viewId` | `viewVersionId` | Draft columns/filters/actions editable | Immutable; cannot grant access | Intersected with current policy |
| Rule | `ruleId` | `ruleVersionId` | Draft AST editable | Immutable validated AST | Workflows and forms pin rule versions |
| Workflow | `workflowId` | `workflowVersionId` | Draft graph editable | Immutable states, transitions, guards, assignments | Instance pins workflow, rule and schema versions at first submit |
| Navigation | Item identity inside the application draft/version | Application version | Draft order/labels editable | Frozen in the application manifest | Runtime navigation comes only from the published manifest |
| Relationship | `relationshipId` | Captured by entity/application versions | Draft configuration | Same-tenant, app-local in MVP | Record links reference stable relationship and field IDs |
| Template | `templateId` + template version | Installed copies get new tenant IDs | Platform-owned source | Install is idempotent and remaps IDs | Installed app then follows application publication rules |

Publication of an application freezes the exact entity, form, view, rule, workflow and navigation versions listed in its manifest. Child drafts may continue after publish; they do not alter the live snapshot.

Implemented manifests use UUID identifiers. The shared fixture is `contracts/application-manifest.v1.json`. New publishes include optional-for-legacy `formSelections`. Navigation entries require `label` and `order`, and may include `viewId`, `entityId` or both. Illustrative aliases in the example below are not stored IDs:

Example normalized snapshot manifest:

```json
{
  "formatVersion": 1,
  "applicationId": "app-id",
  "applicationVersionId": "app-version-id",
  "entityVersions": [{"entityId": "purchase-entity", "versionId": "entity-v1"}],
  "formVersions": [{"formId": "purchase-form", "versionId": "form-v1"}],
  "viewVersions": [{"viewId": "purchase-grid", "versionId": "view-v1"}],
  "workflowVersions": [{"workflowId": "purchase-approval", "versionId": "workflow-v1"}],
  "ruleVersions": [{"ruleId": "amount-rule", "versionId": "rule-v1"}],
  "navigation": [{"label": "Requests", "viewId": "purchase-grid", "order": 10}]
}
```

Field metadata owns type, validation, default, required, unique, option/reference configuration. Form metadata owns placement, display, modes and conditional behavior. Views own allowed columns, sorting/filter presets, actions and display; they cannot grant access. Runtime resolves published versions, then intersects them with current policy and record state. Restricted metadata (e.g., hidden field labels or sensitive formulas) is omitted where it would disclose information.

Implemented view schema lives in `views.definition.parse_view_definition` and `contracts/view-definition.v1.json`. A view definition is a format-version-1 document with `viewId`, `entityId`, `name`, `kind` `grid`, columns, sort, query-language filters, actions and form references. Columns store field IDs and labels; they do not copy entity type or validation. `views_view` stores the draft definition; `views_viewversion` stores an immutable snapshot. Changing a field label does not rewrite a published view snapshot. Views cannot grant record access. Builders with `application.configure` can list, create, read and PATCH draft views. Draft preview returns synthetic sample rows and does not read live records. Later draft view edits do not change the published snapshot.

Implemented form schema lives in `forms.layout.parse_form_definition` and `contracts/form-definition.v1.json`. A form definition is a format-version-1 document with `formId`, `entityId`, `name`, `modes` (`create`/`edit`/`view`) and a layout tree of `section`, `group`, `columns` and `field` nodes. Field nodes store `fieldId` and `span`; they do not copy entity type or validation. Layouts reject unknown keys, duplicate node IDs, duplicate field placement, archived or unknown field IDs, depth above 8 and more than 200 nodes. `forms_form` stores the draft definition; `forms_formversion` stores an immutable snapshot. Changing a field label does not rewrite a published form snapshot. The web field registry `FieldControl` maps every pilot field type to a labeled control with loading, error, disabled and read-only states. Studio draft preview renders those adapters with synthetic samples; live preview stays read-only. `RecordForm` uses React Hook Form and Zod for UX validation and maps `VALIDATION_FAILED` field errors plus conflict codes onto visible fields or a form alert. Hidden or unknown field IDs are not named. The Studio synthetic form check does not write live records. The backend remains authoritative. Builders with `application.configure` can list, create, read and update draft forms at `/organizations/{organizationId}/applications/{applicationId}/entities/{entityId}/forms`. An entity may have multiple forms. Draft form selection lives on `entities_entity.draft_form_selection` and is edited with GET/PATCH `.../form-selection`. The first form create binds empty create, edit and view actions to that form. Publish freezes `formSelections` into the application manifest. View bindings must reference an active view on the same entity; missing views report `FORM_VIEW_MISSING`. The Studio entity editor includes a form layout designer with section, group, column and field insertion, ordering, action form selection, a property editor for form name, modes and layout properties, a synthetic sample preview of the current draft layout, and a responsive preview that stacks columns on narrow screens. Publish freezes active form drafts into immutable `forms_formversion` snapshots and records those IDs in the application manifest. Compatible rollback restores the form version pointers and the frozen selection. Draft runtime is `GET .../forms/{formId}/runtime` or selected `GET .../forms/runtime` for builders with `application.configure` and uses synthetic defaults without live records. Published runtime is `GET /organizations/{organizationId}/entities/{entityId}/forms/{formId}/runtime` or selected `GET .../forms/runtime`. Create, edit and view modes intersect the published layout with current field permissions, omit hidden fields and labels, apply server-provided create defaults and mark view/read-only fields read-only. The Studio entity editor previews those modes from the draft runtime and does not write live records. Runtime fields include sanitized `visibleWhen`, `requiredWhen`, `readOnlyWhen` and `constraint` rules. Evaluation order is permission mask, then visibility, then required, read-only and cross-field constraints against the current payload. Hidden fields stay out of the layout and submit payload; stored hidden values are retained by the backend. Rules that reference unreadable fields are omitted: a `visibleWhen` dependency fail-closes by omitting the field, and a `readOnlyWhen` dependency fail-closes by locking it. Visibility and default cycles are rejected before save and again at runtime. The TypeScript preview uses the same condition evaluator; the backend remains authoritative. The Studio form designer warns before discarding unsaved layout or selection edits and keeps mode preview switches from resetting a dirty layout when the bound form is unchanged. Runtime forms lock submit while a write is in flight, retry an identical create with the same `Idempotency-Key`, and require a reload after a stale record or schema version conflict. Form tests cover rendering, invalid metadata, keyboard submit, stacked columns, error display and raw API bypasses. Disabled UI is not authorization: hidden and read-only fields remain rejected on direct record writes. Published application runtime is `GET /organizations/{organizationId}/runtime/applications` and `GET .../applications/{applicationId}/runtime`. Members open `/organizations/{organizationId}/apps` and follow frozen navigation. Generic record grids query authorized records, omit unreadable columns, and use published form runtime for create, details and edit. Permitted row actions and selections follow current grants; bulk delete reports succeeded and failed records. Loading, empty, forbidden and error states are explicit. Views still grant no record access. List screens keep search, equality filter, sort, page size and cursor in the URL (`q`, `filterField`, `filterValue`, `sort`, `direction`, `pageSize`, `cursor`). Published view filter and sort remain the defaults until the URL overrides them. Reset clears the URL. Next writes the signed `nextCursor`. Previous returns to the first page of the current query by clearing `cursor`. The server query remains authoritative.

### 4.3 Publication algorithm

Lock app/draft, compare expected draft revision, validate references/AST/types/permissions/workflow graph, compute dependency and schema compatibility, require completed approved migration for incompatible changes, freeze immutable versions and manifest, atomically advance active pointer, append audit/outbox. Failures leave old published pointer intact. Preview uses synthetic data or explicitly authorized read-only live mode. Republish old version only after compatibility checks; never blindly roll back data. Existing active instances resolve their pinned versions and compatible record schema. Archived/unpublished app blocks new work; existing tasks remain accessible via authorized task/history paths to avoid stranding work.

Implemented draft validation lives in `applications.validation.validate_application_draft` and `POST /organizations/{organizationId}/applications/{applicationId}/validate`. It revalidates current entity, field, rule, permission, lookup and navigation metadata and returns actionable issues without publishing. Form, view and workflow graphs are checked when those metadata tables exist. Navigation `targetViewId` values must reference an active view on the same application; missing views report `NAVIGATION_VIEW_MISSING`. Form selection is validated against active forms; unbound actions with active forms report `FORM_SELECTION_REQUIRED`, and missing view bindings report `FORM_VIEW_MISSING`.

Implemented publication lives in `applications.publish.publish_application` and `POST /organizations/{organizationId}/applications/{applicationId}/publish`. The service locks the application, compares `expectedDraftRevision`, revalidates the draft, freezes entity schema snapshots and a format-version-1 manifest, then atomically advances `activeVersionId`. Failures leave the previous published pointer intact. Retrying the same published draft revision returns the existing version. Manifest navigation may include `entityId` and/or `viewId`. Outbox invalidation waits on E19. Implemented lifecycle lives in `applications.lifecycle`: `POST .../unpublish`, `.../republish` and `.../archive` require `application.publish` and `expectedDraftRevision`. Unpublish and archive keep the published version pointer. Republish restores that preserved version only when the draft revision still matches `sourceDraftRevision`. Unpublished and archived applications reject record writes while historical record reads, lists and queries remain available. Workflow task visibility waits on E16. Implemented version history is `GET /organizations/{organizationId}/applications/{applicationId}/versions` for builders with `application.configure`. The assisted Studio page at `/organizations/{organizationId}/applications/{applicationId}` edits draft setup and navigation, validates, publishes and lists version history. Implemented preview lives in `applications.preview.preview_application_draft` and `GET /organizations/{organizationId}/applications/{applicationId}/preview`. Default mode is synthetic sample data and does not query live records. Explicit `mode=live` requires `record.read`, applies record scope and field masks, and stays read-only. Studio loads synthetic preview first; live preview is an explicit action. Implemented rollback lives in `applications.rollback.rollback_application_version` and `POST /organizations/{organizationId}/applications/{applicationId}/rollback`. It republishes a compatible older snapshot, restores entity schema pointers, and never rewrites records or published versions. Incompatible live records leave the current published pointer intact. Implemented field dependency scanning lives in `entities.field_dependencies.scan_field_dependencies` and `GET /organizations/{organizationId}/applications/{applicationId}/entities/{entityId}/fields/{fieldId}/dependencies`. Builders with `application.configure` receive rule, permission, lookup-link and saved-filter references by stable field ID. The scanner reports form and view IDs and aliases when a draft or published form layout or view definition references the field. Workflows and templates remain empty until those metadata types exist. The report returns lookup-link and saved-filter IDs without live record IDs or saved-filter names. Archive of a referenced field raises 409 `DEPENDENCY_EXISTS`. Blocking surfaces are rules, lookup links, saved filters, forms, views, workflows and templates. Seeded field permission rows do not block archive. Field labels are display-only. Draft label changes do not rewrite JSONB record payloads or immutable published snapshots. Field aliases stay immutable after create; v1 clients address fields by UUID. The shared policy fixture is `contracts/field-alias-policy.v1.json`. Choice option labels can change without rewriting stored UUIDs. Archived options remain on historical records; new writes reject those IDs, and PATCH may keep an unchanged historical value. Implemented schema-change classification lives in `applications.schema_compat.classify_application_schema_changes` and `GET /organizations/{organizationId}/applications/{applicationId}/schema-changes`. Builders with `application.configure` receive a report comparing each active entity draft to its published snapshot. Compatible changes include labels, optional fields, choice options and unused field archive. Type, precision, required, unique, validation, relationship and new required fields are `migration_required`. Archive of a still-referenced field is `blocked`. Implemented dry-run lives in `applications.migration_preview` and `POST /organizations/{organizationId}/applications/{applicationId}/migrations/preview`. The service scans live records against the draft schema, reports impacted and invalid counts, aggregated issues and suggested backfill, and omits record IDs and stored values. `POST .../migrations/{previewId}/approve` records explicit approval. Preview and approval do not publish or rewrite records. Implemented execution lives in `applications.migration_execute.execute_schema_migration` and `POST .../migrations/{previewId}/execute`. It requires `application.publish`, an approved preview and a matching draft revision. The service locks the application, entities by id and live records by id, re-scans, rebuilds unique reservations and publishes in one transaction. Direct publish of `migration_required` or `blocked` drafts returns 409 `MIGRATION_REQUIRED`. Failed execution leaves the previous published pointer intact. Successful execution pins live records to the newly published schema. Implemented recovery verification lives in `applications.migration_recovery.verify_application_recovery` and `GET .../migrations/recovery`. Failed execution leaves the previous published pointer intact. Execute history is `GET .../migrations/history` and `GET .../migrations/history/{runId}` with actor, progress, failure and reconciliation counts. Irreversible transforms recover through restore and reconciliation; see [MIGRATION_RECOVERY.md](MIGRATION_RECOVERY.md). Implemented historic reads live in `records.schema_read.get_published_entity_schema` and `GET /organizations/{organizationId}/entities/{entityId}/schema`. Records keep `schema_version_id`. Compatible publish leaves that pointer unchanged. Reads interpret stored values, including archived field and option IDs, through the pinned snapshot and overlay current labels where IDs still exist. Query items include the stored `schemaVersionId`. Writes require the current published schema, retain archived values, and pin the record on success. During transactional migration, readers observe the last committed published pointer.

## 5. Dynamic records, query AST and rules

Trace: E03-05 and E03-06. The [master plan](MASTER_PLAN.md) rule example is illustrative. The v1 contract below is authoritative for implementation: keys are `op` / `args` / typed literals, decimal values are strings, and field references are UUIDs.

Records store typed JSONB keyed by immutable field IDs plus relational links, unique-value reservations and revision metadata. See [DATABASE_DESIGN](DATABASE_DESIGN.md) sections 4–5. Implemented canonicalization lives in `records.canonical` and the shared fixture `contracts/record-payload.v1.json`. Authoritative write validation lives in `records.validation.validate_record_write`: unknown, archived, read-only, system and invalid typed values are rejected before persistence. API serializes decimal values as canonical strings, date as YYYY-MM-DD and instants as UTC RFC 3339 strings. Validate input against published schema, then field permission, workflow edit rules, cross-field constraints and quotas. Generic record CRUD persists validated payloads through the ORM. Create applies configured defaults only for currently visible fields. The server assigns record-id, audit and auto-number system fields and rejects client system values. PATCH merges `changes`/`unsetFieldIds` with the stored authorized record, then validates the complete writable result. Updates and deletes require `expectedRecordVersion` or `If-Match`; stale writes return 409 `RECORD_VERSION_CONFLICT` and change nothing. Responses include `ETag: "record-<version>"`. `policy.record_scope.apply_record_scope` applies `own`/`assigned`/`all` before list bounds and before get/update/delete. Assigned currently matches none until workflow tasks exist. Team/department is not a pilot default. `policy.field_masks` omits unreadable fields from record responses and rejects non-writable create/PATCH keys. Unchanged inaccessible fields stay stored. Hidden field IDs are omitted from error payloads. Lookup writes persist same-tenant `record_links` with one target per source field. Delete defaults to restrict, cycles are rejected, and reads mark missing or unauthorized lookup targets. Unique field writes reserve canonical values in `records_recorduniquevalue`; duplicates return 409 `UNIQUE_CONFLICT`. Missing, null and optional blank text skip reservation. Soft delete releases the reservation. Auto-number create locks `records_recordsequence`, writes the formatted value and never reuses committed numbers. Gaps are permitted for later operational repair. Record create requires `Idempotency-Key`; receipts in `records_idempotencyreceipt` are stored in the same transaction, same-key replay re-renders the authorized record, and incompatible reuse returns 409 `IDEMPOTENCY_KEY_REUSED`. Create, update, delete and restore append `records_recordrevision` rows linked to audit events. `GET .../records/{recordId}/history` re-applies current field masks. `GET .../entities/{entityId}/records/deleted` lists scoped recycle-bin records. `POST .../records/{recordId}/restore` requires `record.delete` and revalidates uniqueness and lookup targets; occupied unique values return 409 `UNIQUE_CONFLICT` and leave the record deleted. Soft-deleted rows are retained; there is no record purge route until retention and tenant offboarding are approved. Unknown keys reject; client never receives unauthorized stored values.

### 5.1 Null, missing and empty

| State | Storage | Required check | `eq` to a non-null value | Explicit operators |
|---|---|---|---|---|
| Missing | Key absent | Fails required | False | `is_missing` true; `is_null` false |
| Null | Key present, JSON null | Fails required | False | `is_null` true; `is_missing` false |
| Empty string | `""` | Fails required text | Matches only `""` | Neither `is_null` nor `is_missing` |
| Empty list | `[]` | Allowed for optional multi-select | Matches only `[]` | Neither `is_null` nor `is_missing` |

Comparisons other than the explicit null/missing operators return false when either side is null or missing. Boolean results of a valid expression are always true or false. `not` inverts that boolean, so `not (eq)` is true when the comparison is false because a value is null or missing.

### 5.2 Type coercion

Proposed decision: no implicit coercion across types on write, query or rule evaluation.
- Integer fields accept JSON integers only.
- Decimal/currency fields accept canonical decimal strings only; JSON numbers are rejected.
- Server calculations use `Decimal` through `entities.numeric_fields.calculate_decimal` and revalidate the field scale. Results that exceed the configured scale are rejected.
- Date fields accept `YYYY-MM-DD` only.
- Option and lookup fields accept UUIDs only, never labels.
- Query/rule literals must declare a matching `type`. A decimal field compared with an integer literal is rejected.
- Canonicalization is allowed only inside a type: decimal scale padding to the field scale, UUID case normalization, configured text trim. It is not conversion from another type.

### 5.2.1 Condition evaluation semantics

Trace: E13-02. Conditions use the same v1 AST as queries. Evaluation is two-valued and does not coerce across types.

- Payload keys and field references are canonical lowercase field UUIDs.
- Date-only values compare as `YYYY-MM-DD`. Tenant timezone is display-only and is not applied.
- Datetime literals and stored values are compared as UTC instants. `2027-01-15T05:30:00+05:30` equals `2027-01-15T00:00:00Z`.
- Decimal, currency and percentage values compare with `Decimal` after scale padding. JSON numbers are rejected. `"10.0"` equals `"10.00"` on a scale-2 currency field.
- Multi-select `contains` is option UUID membership. Multi-select `eq` is ordered list equality, matching stored canonical order.
- Empty string and empty list are values, not null or missing.
- Malformed stored values make the comparison false rather than throwing during evaluation.

### 5.3 Expression and query AST (v1)

Implemented definition: `expressions.ast.parse_query_ast` is the shared v1 node parser. `records.query_ast` re-exports it for queries. Condition documents use `{formatVersion: 1, expression}` and are parsed by `expressions.condition_ast.parse_condition_document`. The shared query fixture is `contracts/query-ast.v1.json`; the condition fixture is `contracts/condition-ast.v1.json`. TypeScript preview uses `apps/web/src/lib/expression-ast.ts`, `query-ast.ts` and `condition-ast.ts`. Combination is only through explicit nested `and`/`or` nodes; there is no infix precedence and `and`/`or` require two or more children. `not` requires exactly one child. A parser safety bound rejects nesting deeper than 32 so malformed input cannot exhaust the stack. Product depth is 10, the node cap is 100, `in` lists accept at most 50 values, and evaluation stops after 100 steps. HTTP query is `POST /organizations/{organizationId}/entities/{entityId}/records/query`. `expressions.condition_validate.validate_condition_document` parses a format-version-1 condition against active entity fields, enforces type/operator/depth/node/`in`-list limits, and rejects hidden, archived, unknown or foreign field references with `Condition field IDs must match configured fields.` without naming the field ID. Invalid types return `Condition literals must match the field type.` Unknown operators return `Enter an allowlisted condition operator.` `evaluate_authorized_condition` validates first, masks unreadable payload fields, and evaluates only allowlisted AST operators. String or script expressions are rejected. TypeScript preview uses `previewConditionDocument` against `contracts/condition-ast.v1.json`; the backend remains authoritative. `apps/web/src/components/conditions/condition-editor.tsx` is the reusable condition editor for form, query and workflow configuration. The entity field editor uses it for field rules and refuses to save invalid conditions. Record writes enforce text/multiline `pattern` plus field rules `requiredWhen`, `readOnlyWhen`, `constraint`, `visibleWhen` and `defaultWhen`. Form metadata for layout visibility remains E14; until then, `visibleWhen`/`defaultWhen` on field `validation` are the authoritative server contract. Hidden-value policy: stored values on a condition-hidden field are retained; writes that change, set or unset that field are rejected; static defaults, `defaultWhen`, required and `requiredWhen` are skipped while the field is hidden. Condition visibility is not field-permission authorization. Permission-hidden fields stay masked and unwritable through the existing field-mask path. Field-rule saves remap condition parse errors onto `validation`. Visibility and default rules form a dependency graph; cycles are rejected with `Field rules cannot contain recursive references.` A rule may still read its own field value. Record writes reject stored cycles and stop after 2,000 condition evaluations with `Condition evaluation exceeded the execution cap.` Publish-time rule validation remains later E13 work. Nested, null, boundary and malformed condition cases are covered by unit tests plus Hypothesis (`derandomize`, seed-stable) and a seeded TypeScript generator.

```json
{
  "op": "and",
  "args": [
    {"op": "gt", "left": {"fieldId": "amount-field-id"}, "right": {"type": "decimal", "value": "50000.00"}},
    {"op": "eq", "left": {"fieldId": "department-field-id"}, "right": {"type": "option", "value": "operations-option-id"}}
  ]
}
```

| Operator | Arity | Allowed field types |
|---|---|---|
| `and`, `or` | 2+ args | boolean expressions |
| `not` | 1 arg | boolean expression |
| `eq`, `ne` | field + typed literal, or two compatible fields | all scalar types, option, lookup |
| `gt`, `gte`, `lt`, `lte` | field + typed literal | integer, decimal, currency, percentage, date, time, datetime |
| `in` | field + typed list | same as `eq` |
| `contains` | field + typed literal | text types: substring; multi-select: option UUID membership |
| `is_null`, `is_missing` | field | any optional field |

Reject unknown operators, bad references, mixed incompatible types, regex/functions, excessive depth/nodes, and unreadable or unknown fields. Implemented parsing rejects unknown operators, unknown keys, the legacy `operator`/`conditions` shape, single-child `and`/`or`, empty `in` lists, JSON numbers on decimal/currency/percentage literals, and operator/type mismatches when field metadata is supplied. Attachment fields currently allow only `is_null` and `is_missing`. Formula/rollup arithmetic is later scope. Implemented product caps: depth 10, 100 nodes, 100 evaluation steps, 50 values per `in` list, 3 sort fields, page size default 50 / max 100, search text max 200 characters, statement timeout 5 seconds, and 60 queries per actor per tenant per 60 seconds. Implemented request validation lives in `records.query_request` with `contracts/query-request.v1.json`: configured non-archived field IDs, option membership, text filter length 200, `in` lists of at most 50, at most 3 sort fields, page size default 50 / max 100, and relationship depth 0 or 1. `records.query_ast` and the TypeScript preview reject depth above 10 and more than 100 nodes. `query_entity_records` applies a per-actor rate limit and a 5-second statement timeout, returning `Query timed out.` without SQL. JS preview uses the same fixtures; Python is authoritative.

Queries compile the validated AST to parameterized ORM/SQL using allowlisted fields. Implemented compilation lives in `records.query_compile.compile_record_query`: Django JSONB lookups and typed casts, never customer SQL or string-interpolated predicates. Implemented `records.query_services.query_entity_records` applies tenant queryset bounds and `apply_record_scope` before compile, filter, sort and count. Filtering, sorting or selecting unreadable fields is denied without naming hidden field IDs, and returned payloads are field-masked. Implemented HTTP query is `POST /organizations/{organizationId}/entities/{entityId}/records/query`. Default `relationshipDepth` 0 keeps the existing item payload. `relationshipDepth` 1 adds authorized lookup labels for readable selected lookup and user fields; missing or unauthorized targets stay unlabeled. Runtime grids request depth 1, format cells from published field types, and keep column visibility in the `columns` URL parameter. Published view actions are intersected with current grants. Runtime lists show permitted create, edit, view and delete controls. Published view runtime appends `export` only when the actor has `record.export` and `record.read`; schema reads report the same grant as `canExport`. Runtime lists then offer selected, matching and all-permitted CSV export through the existing export API, which remains the authority. Bulk delete is `POST .../records/bulk-delete`, capped at 50 records, reauthorizes each record, and returns per-record results. Lookup search is `GET .../entities/{entityId}/lookups` and `GET .../lookups/users`. Those routes accept `search`, `pageSize` and a signed `cursor` bound to tenant, actor, policy revision, kind, entity, search fingerprint and page size. Sort uses nulls last and record ID as the final ascending tie-breaker. `records.query_cursor` issues signed cursors scoped to tenant, actor, policy revision, entity and query fingerprint. See [API_SPECIFICATION](API_SPECIFICATION.md) for the cursor contract. `records.saved_filters` stores owner-scoped format-version-1 queries, revalidates them against the current schema and field permissions on load, and executes them through `query_entity_records` so a saved filter grants no extra record access. Saved-filter HTTP is `GET/POST .../entities/{entityId}/saved-filters` and `GET/DELETE .../saved-filters/{filterId}`. Runtime lists keep the selected saved filter in the `savedFilter` URL parameter. Load of a stale saved filter returns 400 without naming field IDs; the owner can still delete it. Published view runtime drops archived columns and returns 400 when sort or filter references an archived field. Hidden-field filter, sort, select, search, count and lookup-label queries fail closed without naming the inaccessible field. Formula and group queries are later scope. Query indexes: `records_own_active_idx` covers own-scope listing, and `indexed` fields receive type-matched JSONB, numeric and trigram expression indexes after plan inspection. Local 10,000-row library p95 is recorded in [QUERY_BENCHMARK.md](QUERY_BENCHMARK.md).

## 6. Transaction boundaries

Trace: E03-08. Exact lock order and uniqueness/sequence rules are in [DATABASE_DESIGN](DATABASE_DESIGN.md) section 8.

| Command | Atomic effects in PostgreSQL | After commit |
|---|---|---|
| Record create | idempotency receipt, quota reservation, auto-number sequence, validated record, links, unique reservations, revision, audit/outbox | Notify/async work |
| Record update/delete/restore | lock/version check, policy, validation, links/unique constraints, revision, audit/outbox | Async delivery, orphan cleanup |
| Publish app | expected draft lock, compatibility validation, immutable snapshots, pointer, audit/outbox | Invalidate versioned caches |
| Transition / task complete | idempotency receipt, lock record/instance/task, authorization + guard, status, close/create tasks, audit/outbox | Deliver notification |
| Import chunk | validated authorized records + checkpoint, unique/quotas, audit/outbox | Progress/report |
| Billing change | verify event/manual authority, subscription/entitlements, event receipt, audit | Notify customer |

Lock order: organization quota/entitlement → application/entity maintenance lock → record → instance → task → sequence rows by field ID → unique/link rows in sorted stable order. Keep network calls outside DB transactions. Unique conflicts and stale versions produce deterministic client errors and no partial writes. Retry transient deadlocks only for replay-safe commands with bounded attempts.

## 7. Workflow execution model

Each workflow version has states (including initial/terminal), transition action, source/target, guard, assignment and editable-field references. Graph validation checks unique IDs, references, reachability, terminal paths and explicit allowed cycles. Multiple guarded branches for same action must have deterministic semantics: proposed MVP rejects ambiguous matches at runtime and rejects detectable overlaps on publish; no matching branch gives a conflict and no state mutation. Do not silently pick an arbitrary approver or branch.

```mermaid
sequenceDiagram
    actor A as Approver
    participant API as REST API
    participant T as Transition service
    participant DB as PostgreSQL
    participant W as Outbox worker
    A->>API: Action + expected version + idempotency key
    API->>T: Validated actor and tenant context
    T->>DB: Begin / lock / check replay
    T->>DB: Resolve pinned definition + current authorization
    T->>T: Validate state, task, guards, separation of duties
    T->>DB: Update state, tasks, audit, event, receipt
    T->>DB: Commit
    T-->>API: Result
    API-->>A: Current state/version
    W->>DB: Lease committed event
    W->>W: Deliver deduplicated notification
    W->>DB: Record outcome / retry
```

At first submit, pin workflow, rule and relevant schema/form versions; subsequent request-changes/resubmissions stay pinned. Assignment policy references stable roles/users; current membership checked at assignment and completion. If approver unavailable, persist explicit blocked assignment/exception without silently advancing. Reassign through authorized audited command. Transition and task-completion routes use same service. Record workflow state is derived from instance (or atomically maintained cached state); direct PATCH cannot change status. Approved terminal records locked in pilot. See PRD for rejection and withdrawal semantics.

## 8. Asynchronous processing

Trace: E03-11. Aligned with accepted [ADR-007](adr/0007-durable-events.md).

### 8.1 Tenant context

Every outbox row and job stores `organization_id`, event/job ID, handler type, payload reference, actor ID when user-originated, and the policy/job version captured at enqueue. Workers never inherit tenant context from a previous lease or pooled connection. Before execution they:
1. Load the job by ID with a worker role that cannot bypass tenant checks.
2. Reconstruct tenant context from the persisted `organization_id`.
3. Confirm the tenant is still active for the action.
4. Revalidate membership/authority for user-originated work.
5. Set transaction-local RLS context, then process.

Missing or mismatched tenant context fails closed. Cross-tenant payload references are rejected.

### 8.2 Dispatch, retries and dead letter

Outbox rows are committed with the business mutation. The dispatcher claims bounded batches in a short transaction, writes a lease owner and expiry, then releases DB locks before I/O. Each attempt increments `attempt_count` and records a safe error.

Proposed retry policy until load tests: exponential backoff with jitter, starting at 5 seconds, cap 15 minutes, maximum 8 attempts for transient provider/network failures. Permanent failures (invalid payload, tenant closed, authorization revoked, unsupported handler) skip remaining retries and move to failed/dead-letter. Operators can retry a dead-letter job only after revalidation; retries remain idempotent.

### 8.3 External side effects

Delivery is at-least-once. Each handler uses a stable delivery key `(organization_id, event_id, action)`. If the provider supports idempotency keys, send that delivery key. If it does not, record the provider response and reconcile unknown outcomes; do not claim exactly-once email or webhook delivery. Duplicate in-app notifications are suppressed by the unique delivery key. Business mutations are not repeated because they already committed with the outbox row.

### 8.4 Scheduling

Pilot scheduling is limited to outbox dispatch and lease expiry recovery. Date-based reminders, digest emails and general automation schedules are later scope and stay disabled. A recovered lease after worker crash may redeliver; handlers must tolerate that. Cancellation, membership revocation and tenant deletion invalidate queued user work before the next side effect.

## 9. Frontend architecture

Studio edits drafts with typed config, explicit save/preview/publish and conflict recovery. Runtime uses published manifest, schema and policy-aware metadata. Field registry resolves type to renderer/formatter/validator; form renderer consumes FormixUI adapters where audited. Form mode create/edit/detail and current workflow state determine allowed UI actions. TanStack Query cache keys include tenant/version/permission scope; cancel requests and clear tenant cache when switching. Zustand only for transient designer state; server state not duplicated into global stores unnecessarily. Forms have accessible validation, loading, empty, permission-denied and stale conflict states. No arbitrary customer JS injection or rendering unsanitized HTML.

## 10. Performance, observability and open decisions

Target measurements in [TEST_PLAN](TEST_PLAN.md). Instrument query latency, tenant-safe request IDs, workflow failures, queue age and migration progress; no personal data in metric labels. Bound result size, exports, upload sizes and expression complexity. Use selective indexes after actual query plans; no speculative search service.

Decisions remain proposed until ADR acceptance. Section 12 traces all 50 source gaps and unresolved decisions to acceptance criteria. Any uncovered risk becomes a new explicit task without renumbering existing IDs.

## 11. Schema evolution and historical records

Trace: E03-09. Full compatibility, dry-run and recovery steps are in [DATABASE_DESIGN](DATABASE_DESIGN.md) section 8.

Compatible changes publish a new immutable snapshot and leave stored record values unchanged. Incompatible changes require a read-only dry-run, approved migration, write blocking, checkpointed execution and reconciliation before the published pointer moves. Failed migrations leave the previous published version in place. Execute attempts persist in migration history with actor, progress, failure and reconciliation counts. Records keep `schema_version_id`; archived fields and removed options remain readable from historical schema snapshots. Compatible publish leaves the stored pointer unchanged until the next successful write or approved migration. Active workflow instances keep pinned workflow, rule and schema versions. A migration or publication that would invalidate those pins is rejected. Rollback of application configuration is a compatible republish, not a rewrite of transformed data. If transformed data cannot be reversed safely, recover through the restore/reconcile runbook.

## 12. Source-gap trace and unresolved decisions

Trace: E03-14. This review maps design coverage only. All 50 gaps remain **Open** in [TODO Appendix A](../TODO.md#appendix-a--source-gap-closure-register) until implementation evidence exists. Design documents are not closure evidence.

### 12.1 Gap trace

| Gap | Design coverage | Acceptance criteria for later closure |
|---|---|---|
| G01 | Tenant context, composite FKs, RLS, 404 for foreign IDs | T01–T03, T13, T21 fail closed across two tenants |
| G02 | Immutable versions, compatibility classes, dry-run migration | Incompatible publish blocked until migration succeeds |
| G03 | Stable field IDs and dependency scan before archive/delete | T11–T12 preserve history and block referenced deletes |
| G04 | Draft/publish separation and atomic pointer | T23: unpublished draft invisible to runtime |
| G05 | Server validation after merge; unknown/system fields rejected | Direct API negatives for T04, T10, T24 |
| G06 | `expectedRecordVersion` / `If-Match` and record-create idempotency receipts | T14 stale update returns 409, no overwrite; create replay has no duplicate effect |
| G07 | Canonical transition, locks, idempotency receipt | T06–T07 one committed approval and one outbox/audit |
| G08 | Pin workflow/rule/schema at submit | T09 in-flight instance ignores later publication |
| G09 | Persist blocked assignment; no silent approve | T28/X11 exception and audited reassignment |
| G10 | Field masks on read/write/query/export | Filter/export leakage tests fail closed |
| G11 | App-local same-tenant `record_links` | T13 foreign lookup rejected by API and DB |
| G12 | Transactional `record_unique_values` | T05 concurrent duplicate: one success |
| G13 | Private objects, scan-ready only, short-lived authorized download | T03 foreign or unscanned download denied; T26 oversize rejected; X16 forged ID, scan failure, expired URL and cleanup |
| G14 | Request IDs; redact secrets and restricted fields | X25 logs contain no synthetic secrets |
| G15 | Append-only revisions and audit | History shows authorized changes only |
| G16 | Restore runbook in DEPLOYMENT | T22 restore reconciles integrity and RPO/RTO |
| G17 | Import preview then bounded commit with error report | T15 mixed rows produce error report, not silent success |
| G18 | Neutralize spreadsheet formula prefixes | T16 exported formula-like cells are safe |
| G19 | Query caps and selective indexes | Benchmark with plans and p95; no unbounded query |
| G20 | Webhook disabled until verified idempotent processing | T29 or documented disabled gateway |
| G21 | Entitlements enforced server-side; grace/read-export policy | T19 expiry behavior matches agreed policy |
| G22 | Staged closure, purge, backup expiry, no resurrection | Closure reconciliation across DB/files/jobs/cache |
| G23 | Outbox, retries, delivery logs | T17–T18 notification failure retries without duplicate transition |
| G24 | UTC instants, date-only values, tenant timezone for display | X13 no float/timezone drift |
| G25 | General automation disabled in pilot | T25 N/A only while automation stays disabled |
| G26 | External webhooks disabled in pilot | Replay tests required before enablement |
| G27 | Basic request/query/file/job caps and quotas | T30 bounded rejection; advanced quotas later |
| G28 | Entities app-local; sharing disabled | Cross-app tests required before enablement |
| G29 | Template install remaps IDs; upgrade policy later | Upgrade dry-run required before self-serve upgrades |
| G30 | Configuration package portability later | Round-trip tests required before enablement |
| G31 | Builder preview synthetic by default; no implicit record access | T23/X02 preview cannot write live data |
| G32 | Cache keys include tenant, actor/policy and metadata version | Two-tenant cache and pooled connection reuse test |
| G33 | Operator has no implicit data access; support grant required | X15 deny and audit unscoped support reads |
| G34 | Incident steps in SECURITY; restore in DEPLOYMENT | Tabletop and recovery evidence before real data |
| G35 | Assisted purchase template, narrow pilot scope | Observed setup feedback; not closed by design docs |
| G36 | Founder discovery, not an engineering close | Written paid-pilot evidence |
| G37 | Support limits remain founder/commercial | Support policy and intake records |
| G38 | Pricing remains a hypothesis | Unit-economics review with actual costs |
| G39 | Independent IP/license review required | E02-07/E02-08 evidence |
| G40 | Privacy inventory and DPDP review before onboarding | Reviewed terms and retention test |
| G41 | CI dependency/secret scanning planned in E04 | Scan, patch and retest evidence |
| G42 | Jobs persist and reconstruct tenant context | T18 worker restart keeps tenant isolation |
| G43 | No blind snapshot rollback after data transform | Migration failure and restore drill |
| G44 | General automation disabled | Partial-action tests required before enablement |
| G45 | Soft delete, restore uniqueness/relationship checks | Recycle-bin restore conflict tests |
| G46 | Responsive accessible UI required; unverified | WCAG/mobile report |
| G47 | Externalized strings later; English-assisted pilot | Locale coverage review before V1 language work |
| G48 | Revocation bumps policy version and clears caches | T20 subsequent requests denied |
| G49 | Versioned purchase template install | Repeatable synthetic install without custom engine logic |
| G50 | Privacy-aware usage metrics later | Activation/retention report without leaking tenant data |

### 12.2 Unresolved decisions

These remain open. Implementation must not treat them as accepted.

| Decision | Proposed default | Testable acceptance |
|---|---|---|
| Founder ADR acceptance | ADR-001 through ADR-009 accepted 2026-12-30 | Implementation evidence remains per related epic |
| Exact physical schema and RLS SQL | Logical design in DATABASE_DESIGN | Migrations plus catalog RLS test on runtime role |
| Session/MFA implementation details | Same-origin Django sessions; MFA for privileged accounts | X14 and privileged MFA enrollment/recovery tests |
| Query/job retry numeric caps | Documented proposed caps | Load test confirms or revises caps without weakening isolation |
| Unique-value normalization beyond trim | Trim, case-sensitive default | Fixture proves configured normalization is stable across versions |
| Restore uniqueness after recycle | Restore fails on conflict | X07 |
| Past dates on purchase required-date | Buyer decision | PRD scenario with agreed rule |
| Permitted file types and scanner | Pilot types are PDF/PNG/JPEG. Local/CI use a signature scanner. Production scanner vendor remains a founder decision; staging and production fail closed without a dedicated scanner. | X16 with synthetic fixtures |
| Email/provider and worker host | Outbox first; Redis optional | T17/T18 with fake provider |
| Supported browsers and deploy target | Proposed lists in TEST_PLAN/DEPLOYMENT | E04/E25 pin actual versions |
| FormixUI reuse | Copied native-control source; package not used | [FORMIXUI_AUDIT.md](FORMIXUI_AUDIT.md) |
| Retention periods and legal terms | Not hardcoded | Qualified privacy review before real data |
| Team/department record scope | Not a pilot default | Explicit later design if enabled |
| Automated billing | Disabled; manual entitlements | Gateway routes absent or T29 if enabled |

E03 documentation can proceed to founder review. E04 implementation still requires accepted architecture, E02 constraints, and pinned runtimes.
