# MFA enrollment and recovery

**Trace:** E05-07. This is an engineering procedure for the current identity baseline. It is not a real-data release approval.

## Who must use MFA

Until tenant roles exist, a privileged account is any `identity.User` with `is_staff` or `is_superuser`. Those accounts can sign in with a password long enough to enroll MFA. After MFA is enabled, password login returns a short-lived challenge and does not create a session until `/api/v1/auth/mfa/verify` succeeds.

Non-privileged accounts may enroll MFA; it is optional for them in this baseline.

## Enrollment

1. Sign in.
2. Open Account and start MFA enrollment.
3. Add the secret or `otpauthUrl` to an authenticator app.
4. Confirm with a current 6-digit code.
5. Store the recovery codes. They are shown once and stored only as digests.

## Recovery

- Use one unused recovery code at the MFA prompt.
- Each recovery code works once.
- If the authenticator and all recovery codes are lost, a platform operator must verify identity out of band, disable MFA on the account, revoke sessions, and require re-enrollment. There is no self-serve bypass.

## Reset after a security event

Password reset revokes sessions. It does not disable MFA. After reset, the user still needs the authenticator or a recovery code.
