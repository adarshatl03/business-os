# MFA enrollment and recovery

**Trace:** E05-07. This is an engineering procedure for the current identity baseline. It is not a real-data release approval.

## Who must use MFA

Until tenant roles exist, a privileged account is any `identity.User` with `is_staff` or `is_superuser`. Those accounts can sign in with a password long enough to enroll MFA. Until enrollment is confirmed, the session can reach `/api/v1/auth/me`, MFA enroll/confirm and logout, and organization, operator and Django admin routes return 403. After MFA is enabled, password login returns a short-lived challenge and does not create a usable session until `/api/v1/auth/mfa/verify` succeeds. Django `/admin/login/` cannot skip that challenge: an MFA-enabled session without verification is rejected for both `/admin/` and `/api/v1`. Tenant, identity user and bootstrap seed admin pages return 403 even after MFA. `/api/v1/auth/mfa/enroll` and `/api/v1/auth/mfa/confirm` cannot replace or disable an already enabled authenticator or rotate its recovery codes; a lost authenticator still requires the operator reset below.

Non-privileged accounts may enroll MFA; it is optional for them in this baseline.

## Enrollment

1. Sign in.
2. Open Account and start MFA enrollment.
3. Add the secret or `otpauthUrl` to an authenticator app.
4. Confirm with a current 6-digit code.
5. Store the recovery codes. They are shown once and stored only as digests. The TOTP secret is encrypted at rest with `IDENTITY_MFA_FERNET_KEY` and is shown only during enrollment. Local, staging and production settings reject a missing or invalid Fernet key.

## Recovery

- Use one unused recovery code at the MFA prompt.
- Each recovery code works once.
- If the authenticator and all recovery codes are lost, a platform operator must verify identity out of band, then run `python manage.py disable_mfa --email USER --confirm-email USER` from `apps/api`. The command clears MFA, deletes recovery codes and challenges, revokes sessions, and requires re-enrollment. It does not print secrets. There is no self-serve bypass.

## Reset after a security event

Password reset revokes sessions. It does not disable MFA. After reset, the user still needs the authenticator or a recovery code.
