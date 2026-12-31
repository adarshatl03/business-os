from __future__ import annotations

from identity.mfa import user_requires_mfa_challenge
from identity.models import User

MFA_VERIFIED_SESSION_KEY = "mfa_verified"


def mark_mfa_verified(request) -> None:  # type: ignore[no-untyped-def]
    request.session[MFA_VERIFIED_SESSION_KEY] = True


def session_satisfies_mfa(request, user: User) -> bool:  # type: ignore[no-untyped-def]
    if not user_requires_mfa_challenge(user):
        return True
    return bool(request.session.get(MFA_VERIFIED_SESSION_KEY))
