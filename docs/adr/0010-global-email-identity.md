# ADR-010 — Global email identity and account states

- **Status:** Proposed
- **Date:** 2026-12-30
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E05-01 in [TODO](../../TODO.md)

## Context

Identity is global. Database design requires a normalized email, password hash and account state. Django's default username user cannot be the long-term identity model, and `AUTH_USER_MODEL` must be set before identity features depend on the default `auth_user` table.

## Decision

- Custom `identity.User` with UUID primary key
- Email is the username field
- Normalization: trim surrounding whitespace and casefold the entire address
- Unique constraint on the stored normalized email
- Account states: `pending_verification`, `active`, `deactivated`
- `is_active` is true only for `active` accounts
- Active accounts require `email_verified_at`
- New self-serve accounts start as `pending_verification`

## Alternatives considered

- Keep Django's default username user: incompatible with email identity and later memberships
- Lowercase only the email domain: allows duplicate accounts that differ only by local-part case
- Treat pending accounts as active: would allow sign-in before verification

## Consequences and risks

Local databases created before this change still contain Django's default `auth_user` tables. Those databases cannot be migrated in place to the custom user model. Recreate the local or isolated e2e database before migrating. Signup, verification, session login, password reset and logout-all are implemented.

## Verification / acceptance

PostgreSQL tests for normalization, unique normalized email, concurrent duplicate insert, invalid state, unnormalized email writes and pending/deactivated inactivity.

## Review record

- [ ] Confirm assumptions and alternatives against actual requirements.
- [ ] Review security, migration, cost and operational implications.
- [ ] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.
