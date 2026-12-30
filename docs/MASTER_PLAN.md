# Dynamic Business Workflow Builder

## Master Product, Architecture & Execution Plan

| Item | Details |
|---|---|
| Document status | Proposed baseline — subject to validation |
| Version | 1.0 |
| Date | 30 December 2026 |
| Product category | Multi-tenant no-code business application platform / Business OS |
| Business model | B2B SaaS subscriptions + paid implementation services |
| Initial market | Kerala, followed by India and international markets |
| Development model | Bootstrapped solo founder |
| Planning assumption | Two hours per day, six days per week |
| Long-term objective | A unified platform for creating, customizing, connecting and automating business applications without writing code |

> **Strategic principle:** Build a reusable platform internally while selling specific business solutions externally. Do not attempt to compete with mature general-purpose platforms feature-for-feature in the first release.

This document converts the master plan into portable Markdown. Interactive diagrams, calculators and checklists are represented as Mermaid diagrams, formulas, tables and Markdown task lists. All requirements, estimates and commercial targets are proposals, not evidence of implementation or market validation.

## Table of contents

1. [Product strategy](#part-1--product-strategy)
2. [Functional requirements](#part-2--functional-requirements)
3. [Security and permissions](#part-3--security-and-permissions)
4. [Technical architecture](#part-4--technical-architecture)
5. [Critical gap and risk register](#part-5--critical-gap-and-risk-register)
6. [Commercial product design](#part-6--commercial-product-design)
7. [Development roadmap](#part-7--development-roadmap)
8. [Testing and quality assurance](#part-8--testing-and-quality-assurance)
9. [Deployment, operations and compliance](#part-9--deployment-operations-and-compliance)
10. [Customer acquisition and validation](#part-10--customer-acquisition-and-validation)
11. [Master execution checklist](#part-11--master-execution-checklist)
12. [Product evolution and next steps](#part-12--product-evolution-and-next-steps)
13. [Reference material and planning limitations](#reference-material-and-planning-limitations)

---

# Part 1 — Product strategy

## 1. Product vision

A business should be able to register an organization, define its business data, create applications, configure screens, implement approval processes, assign permissions and automate repetitive tasks from one platform.

```mermaid
flowchart TD
    OS[Business OS]
    OS --> CRM[CRM]
    OS --> HR[HRMS]
    OS --> PROC[Procurement]
    OS --> INV[Inventory]
    OS --> FIN[Finance]
    OS --> PROJ[Projects]
    OS --> HELP[Helpdesk]
    OS --> DOC[Documents]
    OS --> CUSTOM[Custom applications]
    CRM & HR & PROC & INV & FIN & PROJ & HELP & DOC & CUSTOM --> CORE[Dynamic application platform]
    CORE --> ENGINES[Entity / Form / View / Rules / Workflow / Permissions / Automation / Reporting / Integration / Notifications]
    ENGINES --> BASE[Shared identity, data, security, billing, storage and audit]
```

CRM, HRMS and inventory should be applications built on the shared platform, not separate hardcoded products. Each application should reuse the same infrastructure and generic engines.

## 2. Target customers

| Customer segment | Primary requirement | Priority |
|---|---|---|
| Small businesses with 10–50 employees | Replace spreadsheets and manual processes | P0 |
| Construction companies | Purchase and expense approvals | P0 |
| Service companies | Customer and service tracking | P0 |
| Recruitment agencies | Candidate and document management | P1 |
| Software companies | Internal tools | P1 |
| Educational institutions | Administrative workflows | P2 |
| Manufacturing companies | Inventory and operations | P2 |
| Large enterprises | Complex integrations and governance | P3 |

**Priority definitions:**

- **P0:** Essential for the first commercial release, subject to narrowing the pilot scope.
- **P1:** Required for product growth.
- **P2:** Advanced capabilities.
- **P3:** Long-term enterprise features.

Initially target companies with repetitive administrative workflows, 10–50 employees, an identifiable decision-maker and willingness to pay for implementation.

## 3. Competitor and market gap analysis

| Competitor | Established strength | Opportunity to test |
|---|---|---|
| [Zoho Creator](https://www.zoho.com/creator/) | Comprehensive low-code application development | Simpler assisted implementation |
| [Airtable](https://airtable.com/) | Flexible data management and automation | Process-oriented business applications |
| [Retool](https://retool.com/) | Internal tool development | Accessibility for non-technical owners |
| [Microsoft Power Apps](https://www.microsoft.com/en-in/power-platform/products/power-apps) | Enterprise application ecosystem | Smaller independent businesses |
| [Google AppSheet](https://www.appsheet.com/) | Spreadsheet-based applications | Integrated workflow customization |
| [Bubble](https://bubble.io/) | General-purpose visual web development | Business-specific administration |
| [n8n](https://n8n.io/) | Automation | Combined application and workflow runtime |

### Potential market gaps

| Opportunity | Proposed solution | Validation risk |
|---|---|---|
| Low-code tools can be difficult for customers | Templates and guided configuration | Medium |
| Custom development is expensive | Subscription plus affordable configuration | Medium |
| Per-user licensing may become expensive | Organization-based pricing | Medium |
| Disconnected business systems | Shared entities across applications | Medium |
| Dependence on Excel | Assisted Excel migration | Low–medium |
| Regional businesses need local support | English and Malayalam onboarding | Low–medium |
| Customized approval rules | Business-friendly workflow editor | Medium |
| Vendor lock-in concerns | Full data and configuration export | Medium |

These are differentiation hypotheses, not proven deficiencies in competitors. Existing products already address many of them. Competitive advantage must come from execution, onboarding, specialization and customer experience, not price alone.

---

# Part 2 — Functional requirements

## 4. Platform module inventory

| Domain | Capabilities |
|---|---|
| Platform and identity | Authentication, organizations, workspaces, invitations, subscriptions, tenant administration |
| Application development | Application builder, navigation builder, entity builder, field builder, relationship builder, form builder, view builder, page builder, template manager |
| Business processing | Rules engine, formula engine, workflow builder, task management, automation engine, scheduler, notification engine, approval inbox |
| Data management | Record management, file management, import engine, export engine, search engine, data migration, version management |
| Security and governance | Roles, record permissions, field permissions, audit logs, retention, backups and recovery, security monitoring |
| Reporting and integrations | Dashboard builder, report builder, API management, webhooks, integration manager, localization |
| Commercial operations | Billing, usage metering, customer onboarding, support portal, platform administration, product analytics, documentation |

## 5. Multi-tenant organization management

```mermaid
flowchart TD
    P[SaaS platform] --> A[Organization A]
    P --> B[Organization B]
    A --> AW[Workspace A]
    B --> BW[Workspace B]
    AW --> A1[Application 1]
    AW --> A2[Application 2]
    BW --> B1[Application 1]
    BW --> B2[Application 2]
```

Organizations are isolated security boundaries. Users may belong to multiple organizations; organizations may contain multiple workspaces.

| Requirement | Priority |
|---|---|
| Organization registration | P0 |
| Email verification | P0 |
| Invite users | P0 |
| Organization switching | P0 |
| Owner transfer | P0 |
| Organization suspension | P0 |
| Organization data export | P0 |
| Organization deletion | P0 |
| Default workspace | P0 |
| Multiple workspaces | P1 |
| Departments and branches | P1 |
| Custom branding | P1 |
| Tenant subdomains | P1 |
| Custom domains | P2 |
| SAML/OIDC enterprise SSO | P3 |

Never trust an organization ID, subdomain or request header as authorization. Validate tenant membership on the server for every relevant request and background job.

## 6. Application builder

An application is a collection of entities, forms, views, navigation menus, workflows and permissions.

| Requirement | Priority |
|---|---|
| Create blank application | P0 |
| Create from template | P0 |
| Configure name, description and icon | P0 |
| Add or remove entities | P0 |
| Configure navigation | P0 |
| Publish, unpublish and archive | P0 |
| Application version history | P0 |
| Clone application structure | P1 |
| Import/export application package | P1 |
| Application dependencies | P1 |
| Template upgrades | P2 |
| Application marketplace | P3 |

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validate
    Validate --> Draft: Validation failed
    Validate --> Published: Validation passed
    Published --> Draft: Create new draft version
    Published --> Unpublished
    Unpublished --> Published: Republish validated version
    Published --> Archived
    Unpublished --> Archived
```

Publication produces an immutable configuration snapshot. A new draft must not replace the live version until it passes validation and is published. Archiving must preserve necessary historical information.

## 7. Entity and data builder

An entity represents a business object such as Customer, Employee, Purchase Request or Invoice.

### Supported field types

| Category | Field types | Release |
|---|---|---|
| Text | Single-line, multiline, email, URL, phone | MVP |
| Numeric | Integer, decimal, currency, percentage | MVP |
| Date | Date, time, datetime | MVP |
| Selection | Dropdown, radio, checkbox, multi-select | MVP |
| Boolean | Toggle, yes/no | MVP |
| Relationship | User lookup, record lookup | MVP |
| System | ID, created date, modified date, created by | MVP |
| Generated | Auto-number, workflow status | MVP |
| Files | Attachment, image | MVP |
| Calculated | Formula, derived values | V1 |
| Advanced relationships | Many-to-many, rollup, subtable | V1 |
| Rich content | Rich text, JSON, signature | V2 |
| Geographic | Address, location, coordinates | V2 |
| External | API-backed options, barcode, QR | V2 |

### Field metadata contract (illustrative)

```typescript
interface FieldDefinition {
  id: string;
  entityId: string;
  key: string;
  label: string;
  description?: string;
  type: FieldType;
  required: boolean;
  unique: boolean;
  readOnly: boolean;
  searchable: boolean;
  indexed: boolean;
  defaultValue?: unknown;
  validation: ValidationRule[];
  configuration: Record<string, unknown>;
  status: "active" | "deprecated" | "archived";
}
```

Field IDs are immutable. Changing display labels and API aliases must not destroy stored values or break workflow references. Define whether aliases are versioned and how external clients are migrated.

### Data modelling gaps

| Gap | Required behavior |
|---|---|
| Field rename | Preserve historical data |
| Field deletion | Archive and check dependencies |
| Field type change | Validate and migrate existing data |
| New required field | Require backfill or migration strategy |
| Unique field | Enforce uniqueness transactionally |
| Dropdown option removal | Preserve historical values |
| Lookup deletion | Restrict or apply explicit deletion policy |
| Duplicate record creation | Enforce uniqueness and idempotency |
| Concurrent updates | Detect stale record versions |
| Circular relationships | Validate permitted relationships |
| Cross-tenant relationships | Reject at API and database layers |
| Large record volumes | Server-side filtering and pagination |
| Empty versus null | Consistent comparison semantics |
| Currency precision | Decimal-safe representation |
| Dates and timezones | Distinguish date-only values from UTC timestamps |

Do not use JavaScript floating-point calculations as the authoritative representation of money.

## 8. Form builder

FormixUI may provide reusable rendering components, but the platform must also implement metadata, validation, persistence, designer controls and permissions. The existing library has not been audited for suitability or licensing.

### Proposed designer layout

```text
+----------------+----------------------------------+--------------------+
| FIELD PALETTE  | FORM CANVAS                      | PROPERTIES         |
| Text           | Employee Details                 | Label              |
| Number         | [Employee name                 ] | Type               |
| Date           | [Department] [Joining date]      | Required           |
| Select         | [Supporting documents          ] | Read only          |
| Toggle         |                                  | Validation         |
| File / Lookup  | [Submit]                         | Visibility rules   |
| Section        | Draft / Preview / Publish         | Dependencies       |
+----------------+----------------------------------+--------------------+
```

| Feature | Priority |
|---|---|
| Field insertion and ordering | P0 |
| Drag-and-drop layout | P1 |
| Responsive column layout | P0 |
| Sections and groups | P0 |
| Required field validation | P0 |
| Conditional visibility | P0 |
| Conditional required fields | P0 |
| Conditional read-only fields | P0 |
| Default values | P0 |
| Cross-field validation | P0 |
| Dynamic lookup filtering | P1 |
| Create/edit/view form modes | P0 |
| Workflow-specific form permissions | P0 |
| Tabs and accordions | P1 |
| Repeatable field groups | P1 |
| Multi-step forms | P1 |
| Autosave and draft recovery | P1 |
| Undo and redo | P1 |
| Public forms | P2 |
| Custom components and extensions | P3 |

Entity metadata defines stored data. Form metadata defines presentation. A single entity may have multiple forms. Backend validation and authorization must remain effective even when frontend fields are hidden or disabled.

## 9. View and page builder

| View type | Priority |
|---|---|
| Data grid | P0 |
| Record detail page | P0 |
| Create/edit pages | P0 |
| Saved filtered views | P0 |
| List view | P1 |
| Kanban board | P1 |
| Calendar view | P1 |
| Dashboard | P1 |
| Gallery view | P2 |
| Timeline | P2 |
| Gantt chart | P2 |
| Pivot table | P3 |
| Custom page builder | P3 |

### Grid requirements

- Server-side pagination, filtering and sorting.
- Configurable columns and column visibility.
- Search, row actions, record selection and bulk operations.
- Permission-aware exports.
- Later: grouping, inline editing, conditional formatting, aggregates, virtual scrolling and user-specific preferences.

Use a reusable typed query engine. Do not generate raw SQL from untrusted customer inputs. Limit query complexity, maximum page sizes and bulk operations.

## 10. Rules and formula engine

Implement a shared declarative expression model.

The JSON below is an early illustration. The proposed v1 AST is defined in [SYSTEM_DESIGN](SYSTEM_DESIGN.md) section 5: `op`/`args`, typed literals, decimal strings and UUID field IDs.

```json
{
  "operator": "and",
  "conditions": [
    {
      "fieldId": "purchase_amount",
      "operator": "greater_than",
      "value": 50000
    },
    {
      "fieldId": "department",
      "operator": "equals",
      "value": "operations"
    }
  ]
}
```

| Rule category | Example |
|---|---|
| Visibility | Show travel details when travel is required |
| Validation | End date must follow start date |
| Calculation | Quantity multiplied by unit price |
| Permission | Managers can edit department records |
| Workflow | Amount above ₹50,000 requires finance approval |
| Automation | Notify when a record expires |
| Filtering | Show active customers only |

Future formulas should support arithmetic, comparisons, logical operators, string and date functions, conditions and relationship-based calculations. Specify null handling, type conversion, invalid expressions, circular dependencies, division by zero and execution limits.

Never use arbitrary `eval()` or direct Python execution for customer formulas. Use a typed, allowlisted expression evaluator. Establish frontend/backend parity using shared conformance fixtures; the backend remains authoritative.

## 11. Workflow engine

A workflow governs a business object's lifecycle and permitted transitions. Automation performs actions in response to events. Start with a persistent finite-state machine, not full BPMN orchestration.

```mermaid
flowchart TD
    D[Draft] --> S[Submitted]
    S --> M[Manager review]
    M -->|Reject| R[Rejected]
    M -->|Request changes| D
    M -->|Approve| C{Amount exceeds INR 50,000?}
    C -->|Yes| F[Finance review]
    C -->|No| A[Approved]
    F -->|Approve| A
    F -->|Reject| R
    F -->|Request changes| D
    R -->|Resubmit if allowed| D
```

All transitions require server-side validation and authorization.

| Capability | Priority |
|---|---|
| Configurable states and transitions | P0 |
| Submit, approve, reject | P0 |
| Request changes and resubmit | P0 |
| Cancel workflow | P0 |
| Conditional transitions | P0 |
| User-based task assignment | P0 |
| Role-based task assignment | P0 |
| Sequential approvals | P0 |
| Approval comments and history | P0 |
| Workflow versioning | P0 |
| Parallel approvals | P1 |
| Approval quorum | P1 |
| Manager hierarchy assignment | P1 |
| Delegation and reassignment | P1 |
| Reminders and escalation | P1 |
| SLA and deadline calculation | P1 |
| Visual drag-and-drop editor | P1 |
| Sub-workflows | P2 |
| Cross-application workflows | P2 |
| Advanced BPMN capabilities | P3 |

### Workflow failure scenarios

| Scenario | Expected handling |
|---|---|
| Two managers approve simultaneously | One valid transition; no duplicate effects |
| User double-clicks Approve | Idempotent processing |
| Approver removed from organization | Block unauthorized action; permit authorized reassignment |
| Workflow definition changes | Existing instances remain pinned to original version |
| Approved record is modified | Restrict changes or require reapproval |
| No eligible approver | Route to exception queue |
| Notification fails | Preserve workflow state and retry notification |
| Request is withdrawn | Cancel pending tasks |
| Rule changes mid-process | Apply documented version and evaluation policy |
| Unreachable workflow states | Reject invalid publication |
| Administrative override | Require reason and audit trail |

Workflow correctness takes priority over the designer. Explicitly define separation of duties, self-approval restrictions, rejection/resubmission semantics, terminal states and how data edits invalidate approvals.

## 12. Automation engine

```mermaid
flowchart TD
    T[Trigger: document approaches expiry] --> C{Active and expires within 30 days?}
    C -->|Yes| A[Create renewal task, notify user, update status]
    C -->|No| E[Finish without action]
    A --> L[Execution history]
```

| Triggers | Actions |
|---|---|
| Record created | Send notification |
| Record updated | Update record |
| Field changed | Create record |
| Workflow transitioned | Assign task |
| Approval completed | Send email |
| Scheduled time | Execute webhook |
| Date approaching | Generate report |
| Incoming webhook | Execute configured workflow |
| Manual execution | Call authorized integration |

P0 can be limited to workflow notifications and simple record actions. General automation builder is P1.

Safeguards: retries with backoff, timeouts, per-tenant quotas, duplicate-event protection, loop prevention, execution history and failed-job recovery. Assume background jobs can execute more than once; make side effects idempotent wherever possible.

---

# Part 3 — Security and permissions

## 13. Authorization model

| Layer | Access decision |
|---|---|
| Platform | SaaS administration |
| Organization | Tenant membership |
| Workspace | Assigned workspace |
| Application | Allowed applications |
| Entity | Create, read, update, delete |
| Record | Own records, team records, all permitted records |
| Field | Read, write, hidden |
| Workflow | Submit, approve, reject, cancel |

### Example role matrix

| Permission | Owner | Builder | Manager | Employee | Auditor |
|---|---|---|---|---|---|
| Manage organization | Yes | No | No | No | No |
| Manage billing | Yes | No | No | No | No |
| Configure application | Yes | Yes | No | No | No |
| Publish application | Yes | Assigned | No | No | No |
| Create records | Assigned | Assigned | Yes | Assigned | No |
| View department records | Assigned | Assigned | Yes | Assigned | Assigned |
| Approve requests | Assigned | Assigned | Assigned | No | No |
| Export records | Assigned | Assigned | Assigned | Assigned | Assigned |
| View audit history | Assigned | Assigned | Assigned | No | Yes |

The exact matrix needs product and customer validation. Roles are predefined initially, with custom roles later. Organization ownership or configuration privileges must not silently override sensitive production-data policies. Define deterministic policy precedence and default-deny behavior.

### Security requirements

| Area | Required control |
|---|---|
| Authentication | Secure password hashing, verification and reset |
| Sessions | Expiry, revocation, secure cookies, CSRF protection |
| Authorization | Default-deny server-side enforcement |
| Tenant isolation | Tenant-scoped queries and database-level protection |
| Password attacks | Rate limiting and login protection |
| Privileged accounts | MFA before production |
| Injection | Parameterized database queries |
| XSS | Output encoding and content sanitization |
| File uploads | Type and size checks, private storage, malware scanning |
| API keys | Scoped permissions, expiry, protected/hashed storage as applicable |
| Integration secrets | Encryption and restricted access |
| Webhooks | Signature verification and replay protection |
| SSRF | Restrict outbound destinations and external URLs |
| Data exports | Apply record and field permissions |
| Audit trail | Protected append-only application audit records |
| Backups | Encryption and tested recovery |
| Monitoring | Security alerts and suspicious activity detection |

Use [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) and the [OWASP Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) as design and verification references.

---

# Part 4 — Technical architecture

## 14. Recommended technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Styling | Tailwind CSS |
| Component library | FormixUI plus additional components |
| Form state | React Hook Form |
| Frontend validation | Zod |
| Client state | Zustand |
| Server state | TanStack Query |
| Data grid | TanStack Table |
| Drag and drop | dnd-kit |
| Workflow visualization | React Flow |
| Backend | Django, Django REST Framework |
| Backend validation | Django serializers and metadata validation engine |
| Database | PostgreSQL |
| Background jobs | Celery |
| Queue and cache | Redis |
| File storage | S3-compatible object storage |
| API documentation | OpenAPI |
| Reverse proxy | Nginx or Caddy |
| Frontend testing | Vitest |
| Backend testing | Pytest |
| End-to-end testing | Playwright |
| Infrastructure | Docker |
| CI/CD | GitHub Actions |
| Monitoring | OpenTelemetry-compatible instrumentation and error tracking |

Select supported, compatible versions and check software licenses during repository initialization. Redis and Celery can be deferred until asynchronous work is necessary, provided durable delivery requirements remain satisfied.

## 15. Architecture overview

```mermaid
flowchart TD
    S[Studio] --> WEB[Next.js web application]
    R[Application runtime] --> WEB
    A[Platform administration] --> WEB
    WEB <--> API[Django REST API: authentication, tenant context, authorization, validation, rate limits]
    API --> CORE[Modular monolith]
    CORE --> META[Identity, tenancy, application metadata]
    CORE --> DATA[Dynamic records, query and permissions]
    CORE --> WF[Rules, workflows and automation]
    CORE --> OPS[Import/export, notifications, billing and audit]
    META & DATA & WF & OPS --> DB[(PostgreSQL)]
    CORE --> Q[(Redis queue/cache)]
    CORE --> OBJ[(Private object storage)]
    Q --> WORKER[Background workers]
    WORKER --> DB
    WORKER --> OBJ
```

### Architecture decisions

| Decision | Recommendation |
|---|---|
| Service architecture | Modular monolith |
| Validation | Frontend and backend; backend authoritative |
| Multi-tenancy | Shared database with tenant-scoped records |
| Dynamic schema | Hybrid relational and JSONB |
| Workflow | Persistent state machine |
| Rules | Typed declarative expressions |
| Jobs | Durable queue with retries |
| API style | REST |
| Rendering | Metadata-driven React runtime |
| Publication | Immutable configuration snapshots |
| Mobile | Responsive web/PWA initially |
| Events | Transactional outbox for durable asynchronous delivery |

Do not introduce Kubernetes, Kafka, Elasticsearch, distributed orchestration or independent backend services without demonstrated need.

## 16. Dynamic database architecture

| Approach | Advantage | Disadvantage |
|---|---|---|
| Physical table per entity | Strong SQL capabilities | Complex schema migrations and operations |
| Entity-Attribute-Value (EAV) | Flexible | Difficult joins, queries and reporting |
| JSONB records | Flexible and relatively simple initially | Indexing and integrity require additional design |

**Recommendation:** Hybrid PostgreSQL architecture. Relational tables hold core platform metadata, relationships and integrity-critical structures. JSONB holds dynamic customer-defined values. JSONB does not automatically enforce customer-defined schemas or referential integrity.

## 17. Master database table inventory

| Domain | Proposed tables |
|---|---|
| Identity | `users`, `sessions`, `user_preferences` |
| Tenancy | `organizations`, `memberships`, `workspaces`, `workspace_memberships`, `invitations` |
| Applications | `applications`, `application_versions`, `application_modules`, `navigation_items` |
| Metadata | `entities`, `entity_versions`, `entity_fields`, `field_options`, `entity_relationships` |
| Records | `entity_records`, `record_links`, `record_unique_values`, `record_revisions` |
| Forms | `forms`, `form_versions`, `form_layouts` |
| Views | `views`, `view_versions`, `saved_filters` |
| Rules | `rules`, `rule_versions`, `formulas` |
| Workflows | `workflows`, `workflow_versions`, `workflow_states`, `workflow_transitions` |
| Execution | `workflow_instances`, `workflow_tasks`, `workflow_events` |
| Automations | `automations`, `automation_versions`, `automation_runs`, `outbox_events` |
| Permissions | `roles`, `role_assignments`, `permission_policies`, `field_permissions` |
| Files | `files`, `record_attachments` |
| Notifications | `notifications`, `notification_templates`, `notification_deliveries` |
| Import/export | `import_jobs`, `import_errors`, `export_jobs` |
| Commercial | `plans`, `subscriptions`, `invoices`, `payment_events`, `usage_metrics` |
| Governance | `audit_logs`, `data_retention_policies`, `configuration_changes` |
| Integrations | `integration_connections`, `webhook_endpoints`, `webhook_deliveries` |

This is a target inventory, not an instruction to create every table in the first migration. Final normalization, keys and indexes require the system design phase.

```mermaid
erDiagram
    ORGANIZATION ||--o{ MEMBERSHIP : contains
    USER ||--o{ MEMBERSHIP : joins
    ORGANIZATION ||--o{ WORKSPACE : owns
    WORKSPACE ||--o{ APPLICATION : contains
    APPLICATION ||--o{ APPLICATION_VERSION : publishes
    APPLICATION ||--o{ ENTITY : defines
    ENTITY ||--o{ ENTITY_VERSION : versions
    ENTITY ||--o{ ENTITY_FIELD : defines
    ENTITY ||--o{ ENTITY_RECORD : stores
    ENTITY_VERSION ||--o{ ENTITY_RECORD : validates
    ENTITY_RECORD ||--o{ WORKFLOW_INSTANCE : runs
    WORKFLOW_VERSION ||--o{ WORKFLOW_INSTANCE : pins
    WORKFLOW_INSTANCE ||--o{ WORKFLOW_TASK : assigns
```

### Illustrative SQL

```sql
CREATE TABLE entity_records (
    id UUID PRIMARY KEY,
    organization_id UUID NOT NULL,
    entity_id UUID NOT NULL,
    schema_version_id UUID NOT NULL,
    data JSONB NOT NULL DEFAULT '{}'::jsonb,
    record_version BIGINT NOT NULL DEFAULT 1,
    created_by UUID NOT NULL,
    updated_by UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    CHECK (jsonb_typeof(data) = 'object')
);

CREATE INDEX idx_records_tenant_entity
ON entity_records (organization_id, entity_id);

CREATE INDEX idx_records_json
ON entity_records USING GIN (data);
```

This is not production-ready DDL. It omits referenced tables, foreign keys, tenant-aware composite constraints, row security policies and workload-specific indexes. The GIN index must be evaluated against actual query patterns and write costs.

### Database engineering requirements

- Immutable UUID identities and tenant-aware foreign keys.
- Optimistic concurrency for record updates.
- Transactional unique-value enforcement.
- Atomic sequence generation for auto-number fields.
- Controlled and versioned schema migration.
- Selective indexes for commonly searched fields.
- PostgreSQL Row-Level Security as defense in depth, using a restricted runtime role. Superusers and roles with `BYPASSRLS` bypass these policies; table owners also normally bypass RLS unless forced. Handle tenant context safely with pooled connections and transactions.

## 18. Repository structure

```text
business-os/
├── apps/
│   ├── web/
│   │   ├── app/
│   │   │   ├── auth/
│   │   │   ├── studio/
│   │   │   ├── workspace/
│   │   │   ├── runtime/
│   │   │   └── admin/
│   │   └── src/
│   │       ├── features/
│   │       ├── components/
│   │       ├── engines/
│   │       ├── hooks/
│   │       ├── services/
│   │       └── stores/
│   └── api/
│       ├── config/
│       ├── apps/
│       │   ├── identity/
│       │   ├── tenancy/
│       │   ├── applications/
│       │   ├── metadata/
│       │   ├── records/
│       │   ├── permissions/
│       │   ├── rules/
│       │   ├── workflows/
│       │   ├── automations/
│       │   ├── notifications/
│       │   ├── integrations/
│       │   ├── storage/
│       │   ├── billing/
│       │   └── audit/
│       └── tests/
├── packages/
│   ├── ui/
│   ├── form-renderer/
│   ├── form-builder/
│   ├── workflow-designer/
│   ├── expression-editor/
│   ├── shared-types/
│   ├── api-client/
│   └── configuration-schema/
├── templates/
│   ├── purchase-requests/
│   ├── expense-approvals/
│   └── document-tracker/
├── infrastructure/
│   ├── docker/
│   ├── proxy/
│   └── deployment/
├── docs/
│   ├── architecture/
│   ├── requirements/
│   ├── adr/
│   ├── security/
│   └── api/
├── tests/e2e/
├── .github/workflows/
├── docker-compose.yml
└── README.md
```

Keep FormixUI reusable rather than coupling it to SaaS-specific business logic. This layout is a proposal; actual folders should be introduced as modules are implemented.

## 19. API design

Use generic APIs for dynamic business records rather than generating a new API implementation for each customer-defined entity.

| Method | Endpoint |
|---|---|
| GET | `/api/v1/organizations` |
| POST | `/api/v1/organizations` |
| GET | `/api/v1/organizations/{orgId}/applications` |
| POST | `/api/v1/organizations/{orgId}/applications` |
| POST | `/api/v1/applications/{id}/publish` |
| POST | `/api/v1/applications/{id}/entities` |
| GET | `/api/v1/entities/{id}/schema` |
| POST | `/api/v1/entities/{id}/records` |
| GET | `/api/v1/entities/{id}/records` |
| PATCH | `/api/v1/records/{id}` |
| DELETE | `/api/v1/records/{id}` |
| POST | `/api/v1/entities/{id}/records/query` |
| POST | `/api/v1/records/{id}/transitions/{transitionId}` |
| GET | `/api/v1/workflow-tasks` |
| POST | `/api/v1/workflow-tasks/{id}/complete` |
| POST | `/api/v1/entities/{id}/import` |
| POST | `/api/v1/entities/{id}/export` |

Every resource lookup independently verifies tenant ownership and authorization. Specify consistent errors, request IDs, filtering, pagination limits, API versioning, idempotency keys, concurrency conflict responses, and a single canonical transition service behind all relevant endpoints.

---

# Part 5 — Critical gap and risk register

## 20. Initial gap analysis

| ID | Critical gap | Resolution | Priority |
|---|---|---|---|
| G01 | Cross-tenant data leakage | Tenant context, scoped queries and RLS | P0 |
| G02 | Uncontrolled schema changes | Versioned schemas and migration plans | P0 |
| G03 | Broken field dependencies | Immutable field IDs and dependency tracking | P0 |
| G04 | Published app changes unexpectedly | Draft/publish separation | P0 |
| G05 | Dynamic field validation bypass | Authoritative backend validation | P0 |
| G06 | Concurrent record changes | Optimistic concurrency | P0 |
| G07 | Duplicate approvals | Atomic transitions and idempotency | P0 |
| G08 | Workflow changes during execution | Workflow version pinning | P0 |
| G09 | Missing approvers | Exception handling and reassignment | P0 |
| G10 | Unauthorized field access | Read/write permission enforcement | P0 |
| G11 | Invalid relationship references | Tenant-aware relational constraints | P0 |
| G12 | Record uniqueness race | Transactional database enforcement | P0 |
| G13 | Insecure file downloads | Permission checks and signed URLs | P0 |
| G14 | Sensitive data in application logs | Redaction and restricted logging | P0 |
| G15 | No historical change tracking | Audit trail and record revisions | P0 |
| G16 | Backup exists but cannot restore | Scheduled recovery verification | P0 |
| G17 | Broken or partial imports | Preview, validation and error reports | P0 |
| G18 | Spreadsheet formula injection | Sanitize exports | P0 |
| G19 | Poor query performance | Query limits and selective indexes | P0 |
| G20 | Billing event duplication | Verified, idempotent payment processing | P0 |
| G21 | Expired subscriptions mishandle data | Grace period and export policy | P0 |
| G22 | Tenant deletion leaves data behind | Defined purge and retention process | P0 |
| G23 | Notification delivery failure | Queue, retries and delivery logs | P0 |
| G24 | Timezone inconsistencies | UTC timestamps and tenant timezone | P0 |
| G25 | Automation loops | Event depth and execution limits | P1 |
| G26 | Webhook replay | Signatures and replay protection | P1 |
| G27 | Uncontrolled resource consumption | Tenant quotas and throttling | P1 |
| G28 | Cross-application dependencies | Dependency graph and impact analysis | P1 |
| G29 | Template upgrade breaks customization | Versioning and explicit upgrade policy | P1 |
| G30 | No configuration portability | Application package export/import | P1 |
| G31 | Builder modifies live customer data | Preview and draft isolation | P0 |
| G32 | Cross-tenant cache leakage | Tenant-aware cache keys | P0 |
| G33 | Privileged support misuse | Restricted and audited support access | P0 |
| G34 | No incident response process | Documented recovery and escalation | P0 |
| G35 | Product becomes too complicated | Templates and guided onboarding | P0 |
| G36 | Customers will not pay | Paid pilot validation | P0 |
| G37 | Founder cannot support customers | Scope limits and support processes | P0 |
| G38 | Unprofitable subscription pricing | Usage metering and cost tracking | P0 |
| G39 | Employer IP conflict | Independent development and licensing review | P0 |
| G40 | Customer privacy obligations | Privacy controls and agreements | P0 |
| G41 | Dependency vulnerabilities | Automated scanning and patching | P0 |
| G42 | Jobs lose tenant context | Explicit, validated tenant context | P0 |
| G43 | Unsafe schema rollback | Compatibility checks and recovery plan | P0 |
| G44 | Automation partially changes data | Transactions and compensating actions | P1 |
| G45 | Accidental record deletion | Recycle bin and controlled recovery | P0 |
| G46 | Inaccessible mobile interface | Responsive and accessibility testing | P0 |
| G47 | Lack of regional language support | Externalized translations | P1 |
| G48 | Permission revocation delayed | Cache invalidation and session controls | P0 |
| G49 | No useful default applications | Installable templates | P0 |
| G50 | No product usage visibility | Activation and retention analytics | P0 |

All gaps are initially open/unverified. Add an owner, mitigation status, severity, acceptance criteria, evidence and target release as the backlog is created. Basic resource limits are required before exposing any pilot; advanced quota tooling may be deferred. This register is a starting point, not a claim of exhaustive coverage.

---

# Part 6 — Commercial product design

## 21. Initial application templates

| Template | Capabilities |
|---|---|
| Purchase Requests | Request entry, approval routing, purchase tracking |
| Expense Approvals | Claims, receipts, approval and reimbursement tracking |
| Document Tracker | Expiry dates, renewals and reminders |

Start with one paying pilot. Build the second and third templates to demonstrate platform reusability. Avoid template-specific business logic in core engines. A new condition required by an expense claim should be implemented as a generic engine capability.

## 22. Subscription pricing

| Plan | Monthly fee | Users | Apps | Records | Storage | Features |
|---|---:|---:|---:|---:|---:|---|
| Starter | ₹499 | 5 | 2 | 2,000 | 500 MB | Basic approvals |
| Professional | ₹1,499 | 20 | 10 | 25,000 | 5 GB | Advanced workflows |
| Business | ₹3,999 | 50 | 25 | 100,000 | 20 GB | Integrations and automation |
| Enterprise | Custom | Custom | Custom | Custom | Custom | SSO, infrastructure options, migration and contractual support |

These are experimental prices. A low subscription fee can be unprofitable if personal support and configuration consume significant founder time. Set explicit caps for storage, automation runs, API calls and support.

### Additional revenue sources

| Service | Proposed pricing |
|---|---:|
| Initial process configuration | ₹5,000–₹15,000 |
| Excel migration | ₹2,000–₹10,000 |
| Custom application implementation | ₹10,000–₹50,000 |
| Employee training | ₹2,000–₹5,000 |
| Integration setup | ₹5,000–₹25,000 |
| Additional storage and automation | Usage-based |
| Premium support | Monthly contract |

Paid implementation services are important for early revenue and understanding customer requirements.

## 23. Financial and profitability model

### Example monthly scenario

| Input | Assumption | Monthly amount |
|---|---:|---:|
| Starter | 40 × ₹499 | ₹19,960 |
| Professional | 50 × ₹1,499 | ₹74,950 |
| Business | 20 × ₹3,999 | ₹79,980 |
| **Monthly recurring revenue** | **110 organizations** | **₹1,74,890** |
| Implementation revenue | 2 × ₹10,000 | ₹20,000 |
| **Total monthly revenue** | | **₹1,94,890** |
| Infrastructure | | ₹8,000 |
| Support and operations | | ₹10,000 |
| Other expenses | | ₹5,000 |
| Payment processing | Assumed 2.5% of revenue | ₹4,872.25 |
| **Total modelled expenses** | | **₹27,872.25** |
| **Operating surplus** | Before excluded expenses | **₹1,67,017.75** |
| **Annual recurring revenue** | MRR × 12 | **₹20,98,680** |

```text
MRR = starter_customers * 499
    + professional_customers * 1499
    + business_customers * 3999

Total revenue = MRR + new_implementations * average_setup_fee
Operating expenses = infrastructure + support + other + payment_fees
Operating surplus = total_revenue - operating_expenses
ARR = MRR * 12
```

This is a scenario, not a revenue forecast. It excludes GST and income tax treatment, founder compensation, unentered acquisition costs, refunds and churn. The assumed payment fee is not a provider quotation. Reaching 110 paying organizations is not an easy or guaranteed outcome.

---

# Part 7 — Development roadmap

## 24. Release scope

| Release | Scope |
|---|---|
| MVP — Assisted application platform | Identity, tenancy, entities, basic forms, data grid, records, basic workflows, permissions, audit, one pilot template |
| V1 — Self-service application builder | Visual builders, more templates, advanced approvals, automation, dashboards, billing, guided onboarding |
| V2 — Connected Business OS | Cross-application relationships, advanced reporting, integrations, external portals and broader business modules |
| V3 — Enterprise platform | SSO, advanced governance, environment management, marketplace, SDK and enterprise infrastructure |

The MVP must be narrower than the complete P0–P3 feature inventory. Freeze exact pilot acceptance criteria before development.

## 25. Estimated development effort

| Workstream | Base hours |
|---|---:|
| Market validation | 24 |
| Architecture and project setup | 24 |
| Authentication and tenancy | 36 |
| Entity and dynamic data engine | 72 |
| Form renderer and configuration | 48 |
| Views and record management | 40 |
| Rules and validation | 32 |
| Workflow engine | 64 |
| Permissions and security | 48 |
| Import, export and files | 32 |
| Templates and pilot onboarding | 24 |
| Billing and administration | 24 |
| Testing and deployment | 48 |
| **Base effort** | **516** |
| **30% contingency** | **154.8** |
| **Rounded total** | **671** |

At two hours a day and six days a week, the planned capacity is 12 hours/week, or approximately 52 hours/month. The estimated effort corresponds to roughly 56 weeks / 12.9 months, assuming that capacity is consistently available. Support work, rework and unknown complexity may extend this considerably.

```text
Total hours = ceil(base hours * (1 + contingency / 100))
Estimated weeks = total hours / (hours per day * days per week)
Estimated months = estimated weeks / 4.345
```

A narrow demonstration or pilot can be delivered earlier. The estimate is not a commitment and is not based on measured implementation velocity.

## 26. Implementation milestones

| Indicative weeks | Milestone | Activities | Exit criterion |
|---|---|---|---|
| 1–2 | Discovery and validation | Interviews, problem selection, prototype, pricing | At least one credible paid-pilot opportunity |
| 3–6 | Platform foundation | Repository, CI, authentication, tenant and permission foundations | Two organizations cannot access each other's data |
| 7–13 | Dynamic data engine | Entities, fields, validation, CRUD, lookups, query engine, metadata versions | New entity runs without application-specific code |
| 14–19 | Forms and views | Forms, layouts, grids, detail screens and rules | Published metadata renders a working application |
| 20–27 | Workflow engine | Transitions, approvals, assignments, concurrency, audit | End-to-end purchase request lifecycle |
| 28–33 | Governance and data management | Permissions, files, import/export, recovery, security hardening | Security and integrity tests pass |
| 34–39 | Pilot and commercial operations | Template, onboarding, subscriptions, metering, support and docs | Customer uses an actual business process |
| 40–50 | Stabilization and expansion | Pilot fixes, performance, restores and new templates | Commercial readiness review |
| 51–56+ | Schedule contingency | Rework, residual security fixes and delays | Release gates satisfied |

These are illustrative sequential milestones. Discovery, security and testing must continue throughout development. The contingency period reconciles the milestone outline with the effort-based estimate; neither is a delivery guarantee.

---

# Part 8 — Testing and quality assurance

## 27. Testing strategy

| Test category | Coverage |
|---|---|
| Unit | Expressions, validation and transitions |
| Component | Dynamic forms, field rendering and builders |
| API integration | CRUD, permissions, tenancy and relationships |
| Database integration | Constraints, migrations, concurrency and RLS |
| End-to-end | Complete business processes |
| Security | Tenant isolation, injection, authorization bypass |
| Performance | Filtering, large datasets and bulk operations |
| Recovery | Backup, restore and failed jobs |
| Compatibility | Browsers, mobile screens and API versions |
| Regression | Existing applications after platform upgrades |
| Property-based | Random dynamic schemas, rules and workflows |

### Mandatory acceptance cases

| ID | Test case | Expected result |
|---|---|---|
| T01 | Tenant A requests Tenant B record | Access denied |
| T02 | Tenant A searches Tenant B data | No records returned |
| T03 | Unauthorized file request | Access denied |
| T04 | Submit hidden restricted field | Rejected |
| T05 | Concurrent duplicate unique value | Only one succeeds |
| T06 | Simultaneous approvals | One valid transition |
| T07 | Repeated approval API request | No duplicate effects |
| T08 | Invalid workflow state | Publication blocked |
| T09 | Active workflow edited | Existing instance unaffected |
| T10 | Required field omitted | Validation error |
| T11 | Field renamed | Historical data preserved |
| T12 | Referenced field deleted | Dependency protection applied |
| T13 | Cross-tenant lookup | Rejected |
| T14 | Stale record version update | Conflict response |
| T15 | Invalid spreadsheet import | Error report generated |
| T16 | Malicious spreadsheet formula in export | Formula neutralized |
| T17 | Notification delivery fails | Retry without duplicate transition |
| T18 | Worker restarts during job | Recoverable execution |
| T19 | Subscription expires | Defined grace/read-only policy |
| T20 | User permission revoked | Subsequent unauthorized access blocked |
| T21 | Organization data export | Only authorized tenant data |
| T22 | Backup restored | Verified data integrity |
| T23 | Unpublished configuration accessed | Production access blocked |
| T24 | Invalid expression | Safely rejected |
| T25 | Recursive automation | Execution limit enforced |
| T26 | Oversized file upload | Rejected |
| T27 | Approved record modified | Workflow policy enforced |
| T28 | Approver deactivated | Exception policy applied |
| T29 | Duplicate payment webhook | Subscription updated once |
| T30 | Tenant quota exceeded | Controlled rejection without data loss |

All tests are proposed. No tests have been implemented or executed. Release must be gated on relevant passing tests and documented evidence, not checklist completion alone.

## 28. Non-functional requirements

| Requirement | Initial objective |
|---|---|
| Availability | 99.5% monthly |
| Normal record API latency | p95 below 500 ms under defined test load |
| Common grid queries | p95 below 1 second |
| Usability | Responsive desktop and mobile |
| Accessibility | WCAG 2.2 AA target |
| Recovery point objective | 24 hours initially |
| Recovery time objective | 4 hours initially |
| Supported pilot scale | 10–20 organizations |
| Data volume test | 100,000 records per test entity |
| Security baseline | Applicable OWASP ASVS Level 2 controls |
| Browser support | Supported Chrome, Edge, Firefox and Safari versions |
| Localization | Externalized UI text, tenant timezone and currency |

These are engineering objectives, not measured results or contractual SLAs. Define workload, concurrent users, data distribution and measurement method before evaluating performance.

---

# Part 9 — Deployment, operations and compliance

## 29. Hosting strategy

Free-tier infrastructure, including previously explored Oracle Cloud resources, may be suitable for prototypes where available. Do not rely on free hosting as a long-term production commitment.

| Environment | Purpose |
|---|---|
| Local | Development |
| CI | Automated tests |
| Staging | Release validation |
| Production | Paying customers |

Initial production can use Docker on a small virtual server, PostgreSQL, private object storage, reverse proxy and off-server backups. Separate production and staging access and credentials.

### Illustrative monthly budget

| Expense | Initial budget |
|---|---:|
| Compute | ₹500–₹2,000 |
| Additional database infrastructure | ₹0–₹2,000 |
| Object storage | ₹100–₹500 |
| Transactional email | ₹0–₹1,000 |
| Domain allocation | ₹100–₹200 |
| Backup storage | ₹200–₹500 |
| Monitoring | ₹0–₹500 |
| **Total** | **₹900–₹6,700** |

These are budgeting assumptions, not verified provider quotations. Actual usage, reliability and taxes can increase costs. Zero investment is a reasonable validation goal, not a guarantee for ongoing production.

## 30. Legal and operational readiness

Before processing customer information, prepare:

- Privacy policy and terms of service.
- Customer data-processing agreements where applicable.
- Data retention, deletion and export procedures.
- Subprocessor documentation and access controls.
- Incident response and customer notification procedures.
- Tax, payment and invoicing processes.
- Software licensing and employer IP review.

Consider India's Digital Personal Data Protection framework, including the rules notified in 2025. Obtain professional review of applicable obligations, commencement dates and contractual requirements before launch. This plan does not constitute legal advice or a compliance determination.

Avoid processing Aadhaar documents, banking details, medical records and other high-risk data during early pilots without appropriate safeguards and a legitimate business requirement.

---

# Part 10 — Customer acquisition and validation

## 31. Zero-investment launch strategy

| Step | Action |
|---:|---|
| 1 | Identify 50 local construction companies, service agencies and SMEs |
| 2 | Interview 20 decision-makers and observe actual workflows |
| 3 | Demonstrate a prototype to five businesses using their processes |
| 4 | Seek three pilot commitments, preferably paid setup agreements |
| 5 | Deliver the first application using the reusable platform |
| 6 | Measure usage, time saved, support burden and subscription conversion |

Interview questions should cover current process, users, frequency, errors, time wasted, existing software cost, purchase authority and willingness to pay. Ask customers to demonstrate the current process and respond to a specific proposed price, rather than only asking whether they like the idea.

## 32. Product success metrics

| Metric | Proposed initial target |
|---|---|
| Paid pilot customers | 3 |
| Pilot-to-subscription conversion | 2 of 3 |
| First application configuration | Under 2 hours for supported template |
| Standard onboarding | Under one business day |
| First MRR milestone | ₹10,000 |
| Second MRR milestone | ₹50,000 |
| Third MRR milestone | ₹1 lakh |
| Long-term gross margin | Above 75% |
| Monthly customer churn | Below 3% |
| Successful workflow execution | Above 99% under defined conditions |
| Critical security incidents | Zero target |

Targets are unvalidated. Define metric denominators, track actual behavior and revise targets with evidence.

---

# Part 11 — Master execution checklist

## Business validation

- [ ] Define initial customer segment.
- [ ] Identify one high-value business problem.
- [ ] Conduct 20 customer interviews.
- [ ] Prepare clickable prototype.
- [ ] Validate proposed pricing.
- [ ] Secure a paid pilot.

## Architecture

- [ ] Document architecture decisions.
- [ ] Design tenant isolation.
- [ ] Define metadata schema.
- [ ] Define dynamic record storage.
- [ ] Define application versioning.
- [ ] Design workflow state machine.
- [ ] Design permission evaluation.

## Engineering foundation

- [ ] Initialize monorepo.
- [ ] Configure frontend and backend.
- [ ] Configure PostgreSQL.
- [ ] Configure Docker.
- [ ] Set up CI/CD.
- [ ] Set up automated testing.
- [ ] Configure secrets and environments.

## Core platform

- [ ] Implement authentication.
- [ ] Implement organization management.
- [ ] Implement entity builder.
- [ ] Implement dynamic CRUD.
- [ ] Implement form renderer.
- [ ] Implement view configuration.
- [ ] Implement rules engine.
- [ ] Implement workflow engine.
- [ ] Implement permission engine.
- [ ] Implement audit history.

## Commercial readiness

- [ ] Implement first application template.
- [ ] Implement data import/export.
- [ ] Implement usage quotas.
- [ ] Implement subscription management.
- [ ] Prepare onboarding documentation.
- [ ] Define support processes.
- [ ] Prepare privacy policy and terms.

## Production readiness

- [ ] Complete tenant isolation tests.
- [ ] Complete authorization tests.
- [ ] Complete concurrency tests.
- [ ] Complete performance tests.
- [ ] Verify backup and restore.
- [ ] Configure monitoring.
- [ ] Conduct pilot UAT.
- [ ] Resolve critical defects.
- [ ] Approve commercial release.

---

# Part 12 — Product evolution and next steps

```mermaid
flowchart TD
    A[Dynamic forms: configurable data collection] --> B[Dynamic data platform: entities, records, relationships]
    B --> C[Workflow platform: rules and approvals]
    C --> D[No-code application builder: custom apps and automation]
    D --> E[Connected Business OS: shared data and integrated apps]
    E --> F[Business application ecosystem: marketplace, extensions and enterprise]
```

## Final recommendation

| Decision | Recommendation |
|---|---|
| Positioning | Customizable Business OS |
| Initial product | Assisted Workflow Application Builder |
| First industry | Construction or service businesses |
| First application | Purchase Request and Approval Management |
| First customers | Three local SMEs |
| Architecture | Modular monolith |
| Database model | Hybrid relational and JSONB |
| Initial investment | Zero for validation and prototyping |
| Revenue model | Implementation fees plus monthly subscriptions |
| First recurring revenue target | ₹10,000 MRR |
| Long-term objective | Self-service business application ecosystem |

## Immediate deliverables

1. **Product Requirements Document (PRD):** Freeze first commercial scope, user journeys, use cases, functional and non-functional requirements, exclusions and acceptance criteria.
2. **System Design Document (SDD):** Define architecture, metadata contracts, database schema, transaction boundaries, security model and operational requirements.
3. **Product backlog:** Convert requirements and the gap register into epics, user stories, tasks, dependencies, estimates and acceptance criteria.
4. **Working vertical slice:** Create an entity, configure a form, submit a record, approve it and display audit history entirely through metadata-driven functionality.

### Vertical slice acceptance criteria

- [ ] Two isolated test organizations can be created.
- [ ] An administrator defines a Purchase Request entity without customer-specific code.
- [ ] A published form renders from configuration.
- [ ] A requester submits a valid record; invalid and unauthorized submissions fail.
- [ ] A manager receives the correct approval task.
- [ ] A configurable amount threshold determines whether finance approval is needed.
- [ ] Approval transitions are atomic, authorized and idempotent.
- [ ] The final state and audit history are visible only to authorized users.
- [ ] A new draft does not change existing published behavior.
- [ ] Relevant integration and end-to-end tests pass.

Do not begin with a sophisticated drag-and-drop designer, full CRM/ERP/HRMS, arbitrary code execution, native mobile apps, public marketplace or AI generation. Demonstrate the engine's correctness and customer willingness to pay first.

---

# Reference material and planning limitations

## Reference links

The original plan referenced the following official product and engineering resources. Links are included for portability; they have not been freshly verified during this Markdown conversion.

- [Zoho Creator](https://www.zoho.com/creator/)
- [Airtable](https://airtable.com/)
- [Retool](https://retool.com/)
- [Microsoft Power Apps](https://www.microsoft.com/en-in/power-platform/products/power-apps)
- [Google AppSheet](https://www.appsheet.com/)
- [Bubble](https://bubble.io/)
- [n8n](https://n8n.io/)
- [PostgreSQL JSON types](https://www.postgresql.org/docs/current/datatype-json.html)
- [PostgreSQL row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/)
- [OWASP Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- [Ministry of Electronics and Information Technology, India](https://www.meity.gov.in/)

## Assumptions and limitations

- Solo founder, approximately two hours of daily availability, six days per week, initial Indian SME market and proposed existing technology stack.
- Existing FormixUI source code has not been audited. Reuse assumptions require technical and licensing validation.
- Customer demand, market gaps, willingness to pay, hosting prices and revenue targets have not been independently validated.
- The architecture has not been implemented, benchmarked or security-tested. Schema, code and diagrams are illustrative.
- The 50-gap register is a comprehensive starting point, not proof that all implementation-specific gaps have been discovered.
- This Markdown version reconciles the original effort estimate with its milestone schedule, uses static financial examples instead of interactive calculators, and makes the vertical-slice acceptance checklist explicit. These are planning clarifications, not completed work.
- The exact pilot scope, permission precedence, data migration policy, pricing and commercial/legal obligations remain decisions to validate before launch.

**The key engineering challenge:** building a reliable, secure, versioned dynamic application runtime.

**The key business challenge:** acquiring and retaining paying customers. Both deserve equal attention.
