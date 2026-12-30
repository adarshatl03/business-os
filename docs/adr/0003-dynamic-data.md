# ADR-003 — Hybrid relational metadata and JSONB dynamic records

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E03-05, E03-06, E09–E12 in [TODO](../../TODO.md)

## Context

Customer-defined fields change over time, but relationships, uniqueness and queries need integrity.

## Decision proposal

Store stable field UUID-keyed JSONB scalar values and schema version; relational tenant-aware links, unique reservations, metadata, sequences and revisions. Canonical decimal/date types, bounded typed query compiler.

## Alternatives considered

Physical table per entity: strong typed SQL but dynamic DDL and migration complexity. EAV: flexible but query/join/reporting burden. JSONB only: weak relational integrity.

## Consequences and risks

Selective typed indexes and migration/version semantics are critical. No arbitrary SQL. Revisit typed projection/materialized indexes after benchmarks.

## Verification / acceptance

Concurrent uniqueness, stale updates, lookup constraints, schema changes, 100k-record workload.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).
