# ADR-008 — Minimal infrastructure and assisted commercial MVP

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E02, E04, E21–E26 in [TODO](../../TODO.md)

## Context

Zero initial spend and part-time solo execution require narrow, testable scope.

## Decision proposal

Synthetic vertical slice first; assisted purchase template and safe-pilot controls before real data. Docker-based modest topology, private object storage, off-server backups, same-origin proxy; manual billing with server entitlements if automated gateway disabled.

## Alternatives considered

Full self-service designer / ERP / marketplace now: major unvalidated scope. Kubernetes/search cluster: unjustified operations. Permanent free production: unreliable assumption.

## Consequences and risks

Founder must fund reliable production and support. Track actual effort/cost, validate pricing and customer need before expansion.

## Verification / acceptance

Paid pilot evidence, safe-pilot sign-off, restore/load tests, billing expiry and disabled-feature tests.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).
