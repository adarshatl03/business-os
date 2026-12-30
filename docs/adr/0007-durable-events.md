# ADR-007 — Transactional outbox and at-least-once jobs

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E03-08, E03-11, E16, E19 in [TODO](../../TODO.md)

## Context

Notifications and background work must survive crashes without duplicating business mutations.

## Decision proposal

Business transaction writes outbox + audit + receipt. Bounded leased dispatcher/workers; per-action dedupe, retry/backoff, failure recovery, explicit tenant context. Add Celery/Redis only as justified; DB outbox durable source.

## Alternatives considered

Synchronous provider call in transaction: failure/lock coupling. Fire-and-forget queue publish: crash gap. Exactly-once external claim: not generally achievable.

## Consequences and risks

External providers may duplicate delivery without idempotency; reconcile unknown outcomes. Worker permissions and leases need tests.

## Verification / acceptance

Crash before/after commit, repeated delivery, worker restart, notification failure and tenant revocation tests.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).
