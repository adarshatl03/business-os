# Security, Privacy and Threat Model — BusinessOS

**Status:** proposed security design; no audit, compliance certification or penetration test completed. **Trace:** E03-07, E03-12, E05–E07, E10–E20, E22–E25. Section 2 records authorization precedence. E07-02 implements grant combination in `policy.resolution`. E07-03 implements the central `policy.authorization` service. Existing organization admin and record routes use that service. File, workflow and support HTTP routes must call it when those modules land. Section 3 records the threat model and abuse cases. No real customer data until applicable controls and tests are evidenced. Reference baselines are in [MASTER_PLAN](MASTER_PLAN.md); validate applicable standards and legal obligations before launch.

## 1. Assets and trust boundaries

Assets: tenant records/attachments, configuration and workflows, credentials/sessions, access grants, billing data, audit history, exports, secrets, backups, operational availability. Actors: tenant members, malicious authenticated tenant user, compromised account, configuration-only builder, privileged operator, worker, external provider, anonymous attacker. Trust boundaries: browser/API, API/DB, worker/queue, file storage, external email/payment, operator access, backup/restore and customer offboarding.

Threat assumptions: attacker can change every request ID/header/body, replay a command, inspect browser code, upload malicious content, issue expensive queries, observe counts/timing and attempt cross-tenant references. Frontend restrictions are not authorization.

## 2. Authorization policy contract

Trace: E03-07, E07-02, E07-03, E07-11. Grant combination is implemented in `apps/api/policy/resolution.py`. `apps/api/policy/authorization.py` is the central service: unknown actions deny, and a missing grant denies. Current organization admin and record routes call that service. Owner administration and configuration-only builder roles do not grant record access. Field dependency reports require `application.configure` and return lookup-link IDs without source or target record IDs. Schema-change classification also requires `application.configure` and returns field IDs and compatibility classes without record payloads. Migration dry-run uses the same grant and returns counts, field IDs and issue codes without record IDs or stored values. Migration execution requires `application.publish`. Migration history requires `application.configure` and returns actor IDs, progress, failures and reconciliation counts without record IDs or stored values. Draft form list/create/read/update, draft form selection and draft form runtime also require `application.configure` and do not grant record access. Studio form property edits and synthetic sample preview use those draft configuration routes and sample values; they do not read or write live records. Runtime form submit locks and conflict reloads are client safeguards; record create still requires `Idempotency-Key` and updates still require the current record version on the server. Published form selection requires `record.read` and returns frozen form IDs without draft layouts. Published form runtime requires the matching record grant, omits unreadable fields and labels, omits rule documents that reference unreadable fields, fail-closes visibility or read-only when those rules cannot be evaluated safely, and never treats disabled UI as authorization. Published application runtime is membership-scoped and returns only published snapshots; it grants no record access. Published view runtime requires `record.read`, omits unreadable columns and denies unreadable sort/filter fields without naming them. Runtime list URL parameters do not grant record or field access; search, filter, sort and paging still go through the authorized query service. Direct record writes of omitted hidden fields or locked read-only fields stay rejected; hidden-field errors omit the field ID and label. File metadata tables force tenant RLS and reject cross-tenant attachment links. Local and CI object storage uses private environment buckets and rejects anonymous reads. Upload initiation requires `record.create`, CSRF, declared type/size checks, generated object keys and quota limits. Finalize re-checks the stored object size and PDF/PNG/JPEG bytes, uses only the generated tenant key, and hides foreign file IDs. Files stay quarantined until a clean scan. Infected files are rejected. Scanner failure fails closed and never marks the file ready. Attachment list requires `record.read` and record scope. Link and unlink require `record.update`, field write, a ready file uploaded by the actor, and the current record version. Soft-deleted records cannot be linked. File metadata and download require `record.read`. File cleanup deletes expired unattached objects and orphan keys for one tenant prefix and does not touch another tenant's objects. Download issues a signed GET URL on the object-storage origin, not the application origin. The URL expires after `DOWNLOAD_URL_TTL_SECONDS` (default 60). Downloads use allowlisted PDF/PNG/JPEG types or `application/octet-stream`, and `Content-Disposition: attachment`. Issued URLs remain valid until expiry after access is revoked. Form mutations without CSRF return 403. Selected runtime uses the published or draft selection and still applies the same grants. Published lookup displays resolve only authorized labels and omit labels for missing or unauthorized targets. Draft form runtime returns empty lookup displays and does not read live records. Lookup search cursors bind tenant, actor, policy revision, search fingerprint and page size. `authorize` reloads the membership and may reuse a short tenant-scoped cache entry keyed by policy revision and current role assignments. The owner Policy roles panel is a confirmation UI only; the API still authorizes assignment and revocation. Operator support access requires MFA, owner approval, a 5–120 minute expiry and an unexpired grant. `authorize_support` default-denies missing or expired grants. Members-scope grants cannot authorize `support.records.read`. The operator session is not switched to a tenant member.

Default deny. Unknown action, invalid policy, missing tenant context or inactive membership fails closed.

### 2.1 Decision order

Every protected action evaluates all of the following, in order. A later allow cannot repair an earlier failure.

1. Authenticate an active, unrevoked session.
2. Validate tenant membership and tenant status. Client organization IDs are selectors only.
3. Check subscription entitlement for the action. Entitlement never grants access by itself.
4. Resolve application/entity/action grants. Require a positive allow. Explicit deny at the same action and scope overrides allow.
5. Apply record scope to the queryset before counts, filters, search or export. Query compilation uses `query_entity_records` so tenant and record scope bound the queryset before filter, sort and `total`. HTTP query and lookup search call the same services. Record export uses the same query compiler, intersects `record.read` and `record.export` scopes, and omits unreadable fields. Export artifacts are actor-owned, expire, and reauthorize on download. Owner organization export applies the same record intersection before including records or attachments. Hidden-field filter, sort, select, search, count and lookup labels fail closed without naming the field. Query `relationshipDepth` 1 returns labels only for readable selected lookup fields and authorized targets. Saved filters are owner-scoped, require current `record.read`, revalidate the current schema on load, and grant no extra record access. Stale saved-filter and published-view schema mismatches fail closed without naming field IDs. Bulk delete requires `record.delete` and reauthorizes every selected record; views cannot grant delete. Runtime export actions appear only when `record.export` is granted, and the export API still reauthorizes every request.
6. Apply field read and write masks independently. Deny on a field wins.
7. Enforce workflow state and current task eligibility.
8. Audit sensitive allow and deny outcomes without writing secrets or unauthorized field values.

Record access is the union of valid allow predicates, minus applicable deny predicates. Organization owner, builder, creator and platform operator do not receive implicit production-record rights.

### 2.1.1 Role and grant combination

System role keys are labels for seeded policies. They are not a privilege ladder: `owner` does not outrank `auditor`, and holding one role never inherits another role's grants.

For one action and target:

1. Missing membership, inactive membership, tenant mismatch, deleted tenant, blank action or invalid policy denies.
2. Collect policies from every role assigned to the membership in the same organization.
3. Keep policies whose scope matches the target. Organization policies match without a scope ID. Workspace, application, entity, record, field and workflow policies match only when the target supplies the same UUID.
4. The most specific matching scope wins: field, then record or workflow, then entity, then application, then workspace, then organization.
5. At that winning scope, any explicit deny overrides every allow. Otherwise a matching allow permits the action.
6. Record-scope predicates on winning allows are unioned (`own`, `assigned`, `all`). An allow with no record-scope predicate is unrestricted for that action.
7. Field masks combine separately: any `hidden` wins, otherwise `write` outranks `read`, and a missing field row hides the field. A hidden field denies an otherwise allowed action when the target includes that field.

No matching policy denies.

### 2.2 Scopes

| Scope | Pilot predicates | Enforcement |
|---|---|---|
| Organization | active membership; tenant not suspended for the action | Server request and DB tenant context |
| Application/entity | configure, publish, create, read, update, delete as separate grants | Action-specific permission |
| Record | `own` (created by actor), `assigned` (open workflow task for actor), `all` only with explicit grant | Authorized queryset before counts/filters |
| Field | `read`, `write`, `hidden` | Serialization and mutation validation; indirect query protection |
| Workflow | submit, approve, request changes, reject, withdraw, override | Canonical service + current task eligibility |
| Operator | safe metadata, job operations, scoped support grant | Separate role, MFA, audited expiring grant |

Team/department record scope is not a pilot default. Purchase department is a choice field, not an organization hierarchy. Broader scopes require a later explicit design. Implemented queryset filtering lives in `policy.record_scope.apply_record_scope` and is applied to record list, get, update and delete before any list bound. `own` matches `created_by`. `assigned` unions open workflow-task records and matches none until those tasks exist. `all` requires an explicit grant. Unknown predicates fail closed.

### 2.3 Field masks

- Hidden or unreadable fields are omitted from API responses, history, exports, notifications and error payloads.
- Unreadable fields cannot be used in user-visible filters, sorts, grouping, search, aggregates or lookup displays that would reveal values.
- Write requires field `write` and a non-hidden state. Direct API, import, bulk update and workflow edits use the same mask. Import preview mapping lists only writable non-system, non-attachment fields and omits hidden field IDs. Mapped preview reuses record create defaults, field write checks and `validate_record_write`. Import commit revalidates `record.create` on every batch and compensates created records if the job fails or is cancelled. Import error reports and record CSV exports neutralize formula-like cells before download. Numeric export cells that match the documented decimal format keep their sign. Owner organization export still requires reauthentication and omits records, attachments and schema versions unless the owner also has the matching read/export grants. Hidden fields stay omitted. File export is metadata only; sensitive checksums are omitted.
- A trusted workflow guard may read a hidden field only when the workflow definition explicitly authorizes that evaluation and the result does not disclose the value to an unauthorized actor.
- Historical revisions re-apply current field masks.
- Implemented record and query API masks live in `policy.field_masks`. HTTP query rejects unreadable filter, sort and select fields. Lookup search labels use only readable searchable text fields. Missing field rows hide the field. Field create seeds employee write (read for read-only/system fields), manager read and auditor read. Owner and builder receive no default field rows. Hidden field IDs are omitted from record error payloads. Import, bulk and workflow paths must use the same helpers when those modules land.

### 2.4 Builder versus production data

| Actor | Configuration | Production records |
|---|---|---|
| Builder | Draft, validate, preview, publish if granted | Denied unless a separate record grant exists |
| Organization owner | Tenant administration | Production data only with explicit data grants |
| Requester / approver / auditor | No Studio publish rights by default | Scoped record/task/history access only |
| Operator | Control-plane metadata | Denied unless a time-limited audited support grant is active |

Builder preview uses synthetic data by default. Authorized live preview is read-only and still field-masked. Draft view preview returns synthetic sample rows, empty lookup labels and `liveRecords: false`. Configuration rights never imply export, attachment download or audit-value access. View definitions grant no extra record or field access.

Every grant revocation increments the relevant policy version, invalidates caches, and applies to subsequent requests and queued user actions. Signed download URLs already issued may remain valid until expiry; use very short TTL or authorized proxy for stronger revocation.

## 3. Threat and mitigation register

| Threat | Controls | Verification / backlog |
|---|---|---|
| Cross-tenant IDOR / broken object authorization | Validated membership, scoped resource lookups, composite tenant FKs, RLS | T01/T02/T13, X01; E06/E07 |
| Indirect data leakage | Query field restrictions, masked aggregates, export/notification scope, no raw errors | T04/T21, X02/X03; E07/E12/E18 |
| Session theft / fixation / CSRF | Secure HttpOnly SameSite cookies, rotation, revocation, CSRF, TLS, MFA privileged accounts | T20/X14; E05/E20 |
| Brute force / recovery enumeration | Rate limits, safe uniform responses, expiring single-use digest tokens | X14, E05/E20 |
| Privilege escalation / mass assignment | Default deny, explicit writable fields, current grants, separate admin/builder | T04/T20, X02/X15; E07 |
| SQL injection / unsafe formulas | Parameterized queries, typed AST allowlist and bounds, no eval. Condition evaluation caps depth, nodes, `in` lists and steps; recursive visibility/default rules are rejected | T24; E12/E13 |
| XSS / malicious config | Escape text, sanitize approved rich content, CSP; no arbitrary code | E14/E20; add UI negative fixtures |
| Malicious uploads / object traversal | Private storage, random keys, size/type/hash, quarantine/scan, scoped link and download | T03/T26, X16; E17 |
| Spreadsheet formula injection / archive bomb | No formula execution/macros, bounded parsers, safe export cells, size/row/time limits | T15/T16; E18 |
| Replay / duplicate approval | Idempotency receipt, transaction lock, stale state checks | T06/T07/X09/X10; E16 |
| Worker/cached tenant mix-up | Explicit tenant context, policy/version cache keys, verify membership and tenant state | X01/X12, T18; E19/E20 |
| Webhook spoof/replay, SSRF | Disabled if not used; signature verification, event dedupe, egress restrictions, DNS/redirect validation | T29/X20; E22/E28 |
| Noisy neighbor / resource exhaustion | Request/query/job/file caps, per-tenant throttles, atomic quotas | T30/X18; E20/E22 |
| Unauthorized support access | Separate operator identity, MFA, scoped expiring grant, reason, audit; no unrestricted impersonation | X15; E07/E20/E24 |
| Secret leakage / dependency attack | Secrets store, least privilege, rotation, locked dependencies, CI scanning, log redaction | X25; E04/E20 |
| Data loss / ransomware | Encrypted off-server backups, restore verification, least privilege, deletion safeguards | T22/X23; E23 |
| Privacy retention/offboarding failure | Data inventory, purpose limits, export/purge, documented backup expiry | T21/X17; E24 |

### 3.1 Abuse cases

Trace: E03-12. Each case assumes the attacker can alter IDs, headers, bodies and timing. Expected result is denial without disclosing foreign-tenant existence or restricted values.

| ID | Abuse case | Attack path | Expected result | Evidence |
|---|---|---|---|---|
| AC-01 | Tenant escape | Tenant A session requests Tenant B record, search, count, export or file by ID | 404/deny; no B rows, counts or filenames | T01, T02, T21 |
| AC-02 | IDOR within tenant | Requester fetches another user's record or task by guessing UUID | Deny unless record scope allows | E07 negatives |
| AC-03 | Export leak | Builder or requester exports entity/org data including hidden fields | Export denied or masked to current grants | T21, X02 |
| AC-04 | Cache leak | Sequential Tenant A then Tenant B requests on one pooled connection or shared cache key | B never sees A data or metadata | X01, G32 tests |
| AC-05 | Injection | Query AST, expression, import cell or filename contains SQL/JS/`eval` or formula prefix | Reject or neutralize; no execution | T16, T24 |
| AC-06 | Privilege escalation | Builder PATCHes role, hidden field, workflow status or `allowedActions` | Server ignores client authority; deny or strip | T04, T20, T27 |
| AC-07 | File abuse | Upload executable/oversize file, reuse another tenant object key, download before scan | Reject; object stays private and unattached | T03, T26, X16 |
| AC-08 | Webhook abuse | Unsigned, replayed or SSRF billing/external webhook while disabled or enabled | Disabled routes absent; if enabled, signature/replay/egress checks | T29, X20 |
| AC-09 | Support abuse | Operator reads production records without support grant | Deny and audit | X15 |
| AC-10 | Job tenant mix-up | Worker processes a job after tenant switch or with forged payload tenant | Fail closed; no cross-tenant write or notify | T18 |

## 4. Implementation checklist by control family

### Identity and transport

- [x] Django-supported password hashing, password policy, verify/recovery token expiry and one-time use; revoke sessions after password reset or security-sensitive account change. Evidence: PBKDF2 hashers, verification and reset digest tokens, session revocation after reset.
- [x] Secure cookie attributes, session rotation, TLS, CSRF checks, trusted origins/hosts and secure proxy settings; narrow CORS only if architecture changes. Evidence: HttpOnly SameSite=Lax session and CSRF cookies, 8-hour expiry, login rotation, CSRF on identity POSTs. The browser reads the CSRF token from `/api/v1/auth/csrf` rather than from JavaScript cookie access. Staging and production settings set Secure cookies, SSL redirect, HSTS and require `CSRF_TRUSTED_ORIGINS`. API routes default to authenticated access; health, readiness, schema and public identity endpoints opt out explicitly. API responses send `Cache-Control: no-store`. API and web responses send `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Resource-Policy` and `Content-Security-Policy`. The web CSP currently allows `'unsafe-inline'` scripts and styles because Next.js 16 still emits inline bootstrap without a nonce middleware. Staging and production trust `X-Forwarded-Proto` from the reverse proxy, which must overwrite that header. Same-origin browser proxy remains for local UI.
- [x] MFA for privileged tenant and platform accounts; document recovery, enrollment and revocation. Rate limit authentication and invite/recovery endpoints. Evidence: TOTP enrollment/confirm, login challenge, hashed recovery codes, [MFA.md](MFA.md). Privileged currently means `is_staff` or `is_superuser` until tenant roles exist. MFA-enabled sessions without challenge verification are rejected on `/api/v1` and Django `/admin/`. Tenant, identity user and bootstrap seed admin pages return 403. Enrollment and confirm cannot disable an already enabled authenticator or rotate its recovery codes. Lost-device reset is the operator `disable_mfa` command after out-of-band identity checks. Unenrolled privileged sessions can enroll MFA, read `/auth/me` and sign out; organization, operator and Django admin routes return `MFA_ENROLLMENT_REQUIRED`. TOTP secrets are encrypted at rest with Fernet and `IDENTITY_MFA_FERNET_KEY`. Local, staging and production settings reject a missing or invalid key. [ADR-011](adr/0011-mfa-secret-encryption.md) accepted 2026-12-31.

### Data and tenant isolation

- [ ] Enforce context on all repositories and workers; validate tenant selector and resource independently. Composite FKs and reviewed RLS with restricted non-owner runtime role, transaction-local context. Test pooled reuse.
- [ ] Avoid cross-tenant cache keys, implicit global querysets, unsafe counts, logging of restricted fields or tenant-wide exports without explicit grant.
- [ ] Apply field write checks to direct API, import, bulk update, workflow edits and automation. Server validates unknown/system fields and complete record schema.
- [ ] Immutable published snapshots and pinned workflow versions; migration dry-run and compatible rollback. Transactions, revision checks and idempotency for sensitive mutations.

### Files, jobs and integrations

- [x] Validate actual file bytes/type/size; private buckets with blocked public listing, quarantine, fail-closed malware scan, ready-only attachment, short-lived authorized downloads; orphan cleanup and scan failure handling. Evidence: local/CI private emulator buckets, PDF/PNG/JPEG byte checks, EICAR rejection, scan-failure quarantine, scoped download, expired signed URL denial and tenant-scoped cleanup. Production storage provider and scanner remain founder decisions. Verified: `check.sh` exit 0, Pytest 528 passed including `files/test_lifecycle.py`.
- [ ] Bound parser/resource use; reject executable formats/macros for pilot and prevent CSV/XLSX formula injection. Do not dereference untrusted URLs.
- [ ] Jobs carry tenant identity and safe references; re-check user access at execution/delivery, no orphan execution for closed tenant. Bounded retries, dead-letter queue, external side-effect reconciliation.
- [ ] External webhooks disabled by default. If enabled, verify signature and replay window, dedupe provider event, restrict outbound destinations and redirect/DNS behavior. Encrypt integration credentials; redact payload secrets.

### Operations

- [ ] Protected secrets, separate environments, database roles and cloud credentials; rotate secrets and restrict CI deploy privileges. Dependencies/license scan, patch process, production debug disabled.
- [ ] Audit high-impact actions: login/security changes, grant changes, publish, record mutation, transition, export, support grants, billing, closure. Append-only application audit, protected retention deletion, no passwords/tokens/full sensitive payloads; no claim of tamper-proofing against DB administrators. Partial evidence: `audit.append_audit_event` records tenant organization mutations, application publish/unpublish/republish/rollback/archive, support-grant request, approval, revoke, deny and member-read events, and `record.export` counts with redacted before/after details. Runtime role cannot UPDATE or DELETE audit rows. `GET /organizations/{id}/audit-events` requires `audit.read` and returns redacted details. Remaining action coverage and retention deletion stay open.
- [ ] Alert suspicious authentication, cross-tenant denial spikes, abnormal downloads/exports, queue failures and backup issues. Verify restore, incident runbook and communication decision process.

## 5. Privacy and retention design

Initial pilot avoids high-risk personal records (Aadhaar, banking, medical and similar documents) unless independently reviewed and specifically permitted. Process only necessary employee/business contact data and purchase records. Complete inventory before customer onboarding:

| Category | Purpose | Required decision |
|---|---|---|
| Account/member | Identity and access | Retention, deletion, account linking |
| Business records | Customer workflow | Ownership, lawful/contractual basis, export and deletion |
| Attachments | Supporting evidence | Allowed types, scan provider, region, retention |
| Audit and security logs | Accountability and incident detection | Minimal data, access, expiry and legal hold |
| Billing | Entitlements and accounting | Tax/retention review; no raw card data |
| Jobs/exports | Transfer and reporting | Short-lived artifact expiry, access revocation |
| Backups | Recovery | Encryption, region, expiry and deletion limitations |

Create customer-reviewed privacy notice, terms, DPA where applicable, subprocessors list, data request procedure, support policy and retention schedule. Seek qualified advice on applicable Indian DPDP obligations and effective dates; this is not a legal compliance opinion. For closure: authorized request/re-authentication → export opportunity → cancel sessions/jobs and disable writes → staged purge of DB/files/cache/provider artifacts → reconciliation and minimal completion audit → backup expiry or deletion according to policy. Prevent restored backups from resurrecting already-purged tenants. Record legal holds and exception reasons.

## 6. Incident handling

1. Detect and classify; log time, affected services and safe correlation IDs; restrict ongoing access and preserve evidence.
2. Contain: suspend affected sessions/credentials/tenant paths as necessary, disable risky endpoints/jobs, rotate exposed secrets. Avoid destructive actions that erase evidence.
3. Investigate scope and tenant impact, establish recovery plan and authorized contacts. Decide notifications with qualified legal/compliance advice and applicable timelines.
4. Restore/reconcile, verify data integrity and isolation before reopening writes; monitor recurrence.
5. Document timeline, root cause, remediation, customer communication and regression tests; track owner and closure.

## 7. Real-data release gate

No unresolved critical/high-severity issue affecting enabled scope; no unexplained data loss or isolation failure. Document exceptions only for genuinely disabled/non-applicable features, with owner, rationale and review date. Require evidence for two-tenant isolation, actual runtime RLS role, revocation, field masking, secure uploads/exports, concurrency/replay, backup recovery, MFA, monitoring, privacy review and customer scope. External review required where appropriate; do not claim OWASP or legal compliance from checklist completion alone.
