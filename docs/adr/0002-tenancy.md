# ADR-002 — Shared database with tenant-scoped rows and RLS

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E03-03, E03-07, E06, E07 in [TODO](../../TODO.md)

## Context

Organizations are security boundaries; cost and operations must remain manageable for early SMEs.

## Decision proposal

Shared PostgreSQL database with non-null organization ownership, composite tenant FKs, explicit service context, reviewed RLS and restricted non-owner runtime role. Default workspace initially; entities app-local until cross-app design is approved.

## Alternatives considered

Schema-per-tenant/database-per-tenant: stronger physical separation options but provisioning/migrations/backup overhead. Service filtering alone: too fragile as sole control.

## Consequences and risks

RLS not a substitute for record/field policy. Bootstrap and pooled connections require careful design. Dedicated tenant infrastructure remains future option.

## Verification / acceptance

Two-tenant negative tests, actual runtime role and connection reuse, worker/export/cache paths; no foreign references.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).
