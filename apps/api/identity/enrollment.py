from __future__ import annotations

from identity.models import User

PRIVILEGED_ENROLLMENT_API_PATHS = frozenset(
    {
        "/api/v1/auth/csrf",
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
        "/api/v1/auth/logout-all",
        "/api/v1/auth/me",
        "/api/v1/auth/mfa/confirm",
        "/api/v1/auth/mfa/enroll",
        "/api/v1/health",
        "/api/v1/ready",
        "/api/v1/schema",
    }
)

PRIVILEGED_ENROLLMENT_ADMIN_PREFIXES = (
    "/admin/login",
    "/admin/logout",
)

ENROLLMENT_REQUIRED_MESSAGE = "Complete MFA enrollment before using this account."


def privileged_enrollment_incomplete(user: User | None) -> bool:
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False)
        and getattr(user, "is_privileged", False)
        and not getattr(user, "mfa_enabled", False)
    )


def path_allowed_during_enrollment(path: str) -> bool:
    if path in PRIVILEGED_ENROLLMENT_API_PATHS:
        return True
    return any(
        path == prefix or path.startswith(f"{prefix}/")
        for prefix in PRIVILEGED_ENROLLMENT_ADMIN_PREFIXES
    )
