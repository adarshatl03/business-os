# ADR-006 — Same-origin revocable session authentication

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E03-10, E05–E07 in [TODO](../../TODO.md)

## Context

Browser-first application needs secure, revocable tenant access with minimal auth complexity.

## Decision proposal

Same-origin gateway, Django-backed secure HttpOnly session cookies, CSRF, rotation/revocation, active membership check each request and MFA for privileged accounts. Tenant selector is never authorization.

## Alternatives considered

Long-lived browser-stored bearer token: revocation and exposure concerns. External identity provider: possible later but dependency/cost not yet validated.

## Consequences and risks

Implement safe recovery, session lifecycle, CSRF, rate limiting and authorization. Native apps/SSO require separate reviewed contract.

## Verification / acceptance

Session fixation/revocation, CSRF, replayed reset, tenant switch and privilege change tests.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).
