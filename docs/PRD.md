# Product Requirements Document — BusinessOS

**Version:** 0.1 • **Status:** proposed; requires founder and pilot customer review • **Traceability:** E01–E02, E21–E26 in [TODO](../TODO.md). [Master plan](MASTER_PLAN.md) defines the long-term vision.

## 1. Problem and positioning

SMEs often coordinate repetitive requests, approvals and records across spreadsheets, messages and email. The first offering replaces one such workflow with a configured web application, controlled roles, an approval inbox and traceable history. The long-term product is a configurable Business OS; the first buyer is not purchasing a general-purpose no-code development environment.

Initial segment hypothesis: construction or service companies with 10–50 staff, an owner/operations manager able to authorize purchase, frequent purchasing requests and an existing manual approval process. Start in Kerala with English-assisted onboarding; Malayalam support may be validated separately. No verified market demand, customer commitment or willingness to pay exists in these documents.

## 2. Outcomes and validation

| Outcome | Proposed metric | Evidence |
|---|---|---|
| Buyer discovery | 20 qualified interviews, 5 demos | Interview notes, workflow samples with identifiers removed |
| Paid pilot | 1 first signed paid pilot, aim for 3 commitments | Agreement, explicit scope, decision-maker and fee |
| Repeatable onboarding | Supported template configured in under 2 hours after requirements/data mapping | Timed setup; no customer-specific code |
| Workflow value | Baseline vs observed approval time, manual follow-ups and missing requests | Pilot observations; define target with buyer |
| Adoption | Weekly active requesters/approvers, completed requests, abandonment | Tenant-safe usage metrics |
| Conversion | Aim for 2 of 3 pilots to continue paid subscription | Invoices/renewals, not verbal interest |
| Financial milestone | ₹10,000 MRR first target | Collected recurring revenue, distinguish setup fees |

Interview: show current workflow, decision rules, volume, approvers, exceptions, cost of delay, current tools, ownership, permitted data, budget and buying process. Test a specific fee and implementation scope. Do not interpret feature requests or positive feedback as a purchase commitment.

## 3. Personas and access boundaries

| Persona | Job to be done | Authority |
|---|---|---|
| Organization owner | Invite employees, select plan, manage configuration access and offboarding | Tenant admin; production data only when separately authorized |
| Builder/implementer | Create/configure entity, forms, views, rules and workflows | Draft/preview/publish permissions as assigned; no default business data access |
| Requester | Create/edit own draft, submit, track, withdraw or resubmit | Own records and explicitly permitted fields/actions |
| Manager approver | Review assigned requests, decide or request changes | Scoped task and record access; no self-approval by default |
| Finance approver | Review eligible high-value requests | Assigned task; only required business fields |
| Auditor | Review authorized history and evidence | Read-only, scoped export if granted |
| Platform operator | Maintain service, investigate failures | Operational metadata; time-limited audited support grant for any customer data |

## 4. Release boundaries

| Stage | Enabled scope | Gate |
|---|---|---|
| Synthetic demo | Two fake tenants, one entity, basic published form/grid, approval state machine and audit | B–E for exercised paths; never real data |
| Assisted paid pilot | One purchase template; restricted configuration UI; account/tenant/roles, files, import/export where enabled, operational and privacy safeguards | F before real data; signed scope; manual billing permitted with working entitlements |
| Commercial MVP | Stable pilot with support, monitoring, billing/usage policies, recovery and tested customer workflows | G; all applicable P0 items satisfied or explicitly excluded and disabled |
| V1 | Self-service builder, richer templates, advanced workflows/automation/reporting | E27–E28, validated demand |
| V2/V3 | Connected Business OS, integrations, advanced governance, marketplace/enterprise | E29–E30 |

Out of first pilot: complete procurement/ERP/CRM/HRMS, accounting ledger, GST filing, supplier ordering/payment, native apps, AI generation, arbitrary code, public forms/marketplace, enterprise SSO, custom domains, general external webhooks, complex visual designer, multi-currency conversion, parallel approval/quorum. Features excluded from scope must be disabled at API and UI; simply hiding them is insufficient.

## 5. Core functional requirements

| ID | Requirement | Epic | Acceptance outcome |
|---|---|---|---|
| FR-01 | Account registration, verification, login/logout/reset, privileged MFA, session revocation | E05 | Revoked/unverified access fails; recovery safe |
| FR-02 | Organization creation, invitation, switching, owner transfer, suspension and closure | E06/E24 | Tenant membership checked on every access; last owner protected |
| FR-03 | Role/entity/record/field/transition authorization and audit | E07/E20 | Explicit permissions, masked results, negative tests |
| FR-04 | App draft, navigation, immutable publication, preview/archive and history | E08 | Invalid or conflicting publication rejected; live config stable |
| FR-05 | Entity and field metadata, common data types, lookups, options | E09 | Generic schema configured without custom endpoints |
| FR-06 | Validated generic CRUD, uniqueness, relationships, versioning, numbering, recycle bin | E10 | Concurrent writes safe; invalid links rejected |
| FR-07 | Dependency checking, compatible evolution and migration dry run/recovery | E11 | Rename preserves data; unsafe change blocked |
| FR-08 | Bounded typed queries, sort/filter/search and pagination | E12 | Unauthorized fields cannot be inferred; stable ordering |
| FR-09 | Shared conditions, validation and visibility rules | E13 | Server authoritative; common fixtures agree |
| FR-10 | Responsive metadata-driven forms and assisted configuration | E14 | Create/edit/detail modes respect permissions and validation |
| FR-11 | Runtime navigation, configurable grids, detail, saved filters | E15 | No unpublished data/configuration leakage |
| FR-12 | Workflow states, guards, assignments, transitions and inbox | E16 | Threshold branches, replay/concurrency, task exceptions correct |
| FR-13 | Private scanned attachments, upload/download permissions | E17 | Quarantine until safe; unauthorized access denied |
| FR-14 | Import preview, validation, bounded commit, authorized export | E18 | Error report; no unsafe spreadsheet execution or leakage |
| FR-15 | Durable notifications and retryable jobs | E19 | Committed transitions survive provider failure |
| FR-16 | Subscription states, plan limits and usage | E22 | Expiry/downgrade preserves data; quotas race-safe |
| FR-17 | Operational health, backups, restore and privacy/offboarding | E23/E24 | Tested recovery and controlled export/purge |
| FR-18 | Versioned pilot template, installation, support and UAT | E21/E25/E26 | Customer completes agreed workflow without custom engine logic |

The detailed requirements for future capabilities remain in the master plan and TODO. FR IDs are supplemental cross-references, not replacements for story IDs.

## 6. First template: Purchase Request

### Data contract (business labels; stored IDs are immutable UUIDs)

| Field | Type | Required / rule |
|---|---|---|
| Request number | Auto-number | Server assigned; unique within entity/tenant |
| Requester | User lookup | Current authorized user; not spoofable |
| Department | Choice | Configured options (not organization hierarchy in pilot) |
| Item name | Text | Required, max 200 characters proposed |
| Quantity | Integer | Positive, bounded by schema |
| Estimated amount | Currency INR | Positive, exact scale 2; represents whole request total |
| Required date | Date only | Valid date; whether past dates allowed is pilot decision |
| Supporting documents | Attachments | Optional; scan-ready files only |
| Status | System workflow field | Read-only; transition service only |
| Created/updated metadata | System fields | Server assigned |

Pilot is single-item requests; multi-line items and PO conversion are not included. Amount is entered as total and not recalculated from a hidden unit price. Threshold is configurable metadata, default INR 50,000.00, strictly greater routes to finance. Finance is sequential after manager approval. Tenant-specific exceptions need explicit configuration and acceptance, not hardcoded conditionals.

### Lifecycle and screens

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> ManagerReview: Submit
    ManagerReview --> Approved: Approve, amount <= threshold
    ManagerReview --> FinanceReview: Approve, amount > threshold
    FinanceReview --> Approved: Approve
    ManagerReview --> ChangesRequested: Request changes
    FinanceReview --> ChangesRequested: Request changes
    ChangesRequested --> ManagerReview: Resubmit
    ManagerReview --> Rejected: Reject
    FinanceReview --> Rejected: Reject
    Draft --> Withdrawn: Withdraw
    ChangesRequested --> Withdrawn: Withdraw
    ManagerReview --> Withdrawn: Withdraw
    FinanceReview --> Withdrawn: Withdraw
    Approved --> [*]
    Rejected --> [*]
    Withdrawn --> [*]
```

**Proposed resolution of an ambiguity in the source:** request-changes permits editing/resubmission in the same pinned instance; rejection is terminal. A rejected requester may create a new linked draft through a permitted copy/restart action, not mutate the rejected instance. Pilot-approved records are locked for business fields. A later revision/reapproval flow must be explicit. Resubmission and withdrawal cancel old pending tasks; approved/rejected/withdrawn states cannot be approved again. If there is no eligible approver, queue an audited exception and block progress until authorized reassignment; never auto-approve. Requester cannot approve own request by default; a second eligible person must be available.

| Screen | Primary actions and empty/error behavior |
|---|---|
| Sign in / verification / invite | Accessible identity forms; safe invalid/expired link errors |
| Organization chooser | Only active memberships; clear tenant switch and cache reset |
| App list | Installed, authorized published applications; no access state |
| Studio | Assisted metadata editor, validation report, preview, publish/version history |
| Purchase grid | Search/filter/sort own or authorized scope; pagination; no-results state |
| Record form/detail | Draft edit, submit, allowed actions; field validation and stale edit conflict |
| Approval inbox | Assigned open tasks; pending/closed view; empty state; approve/reject/change comments |
| Record history | State transitions, authorized audit summary and linked tasks |
| Tenant settings | Members, roles, entitlements, data export/closure requests |
| Operator console | Tenant status, jobs/exceptions, safe metrics, audited support access |

## 7. Acceptance scenarios for the vertical slice

| ID | Given / when | Then |
|---|---|---|
| VA-01 | Two organizations with same app and distinct fake data | Every ID/search/count/export stays within authorized tenant |
| VA-02 | Builder configures and publishes metadata | Runtime renders generic form and view; draft edits do not change published runtime |
| VA-03 | Requester submits valid draft | Manager task created once; invalid/forbidden fields rejected |
| VA-04 | Manager approves 49,999.99 or 50,000.00 INR | Approved with no finance task |
| VA-05 | Manager approves 50,000.01 INR | One finance task; finance approval reaches Approved |
| VA-06 | Reject/request changes/resubmit/withdraw | Terminal or editable state follows defined policy; old tasks closed |
| VA-07 | Two approvers race or identical request replayed | One committed transition; no duplicate audit/outbox/task |
| VA-08 | New workflow published mid-instance | Existing instance still uses pinned workflow and rules |
| VA-09 | Approver deactivated | Completion rejected; reassignment audited |
| VA-10 | Approved record directly patched | Forbidden business changes rejected; history retained |
| VA-11 | Notification provider fails | Workflow remains committed; retry tracked |
| VA-12 | New template installed in tenant B | IDs remapped; no tenant A references or business data |

All cases use synthetic data until safe-pilot sign-off. See [TEST_PLAN](TEST_PLAN.md) for the 55 baseline test scenarios and release evidence.

## 8. Non-functional targets and commercial assumptions

99.5% availability objective; normal record API p95 <500 ms, common grid p95 <1 s under defined load; 100,000 test records per entity; 10–20 pilot organizations as initial scale objective; responsive UI and WCAG 2.2 AA target; RPO 24h, RTO 4h, applicable OWASP ASVS Level 2 controls. These are unmeasured targets, not contractual promises. Load profile and retention policy must be agreed before pilot. See security, testing and deployment documents.

Test organization pricing from the master plan (₹499 / ₹1,499 / ₹3,999 monthly) and ₹5,000–₹15,000 assisted configuration; not fixed tariffs. For a high-touch pilot, scope the setup fee, support cap, storage/users/records and payment/grace policy separately. Manual billing is acceptable only with server-enforced entitlements and disabled gateway endpoints. No indefinite free production hosting assumption.

## 9. Launch checklist and open decisions

- [ ] Select one customer segment; record actual interviews and paid pilot agreement (E01).
- [ ] Confirm purchase rules, role scopes, required fields, rejected-copy/resubmission policy and permitted file types with buyer (E02).
- [ ] Confirm data categories, retention, export, processor terms, billing/tax and applicable legal requirements with qualified review (E24).
- [ ] Validate FormixUI fit and independent IP/license provenance (E02/E04).
- [ ] Approve ADRs, scope and acceptance criteria; establish story estimates after first slice (E03).
- [ ] Obtain passing security, restore and UAT evidence for the enabled scope (E20/E23/E25/E26).

Founder review: pending. Pilot customer review: pending. Release decision: no-go until evidence exists.
