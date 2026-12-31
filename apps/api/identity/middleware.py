from __future__ import annotations

from collections.abc import Callable

from django.contrib.auth import logout
from django.http import HttpRequest, HttpResponse

from identity.mfa_session import session_satisfies_mfa


class MfaSessionMiddleware:
    """Drop sessions that skipped the MFA challenge for an MFA-enabled account."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        user = getattr(request, "user", None)
        if (
            user is not None
            and getattr(user, "is_authenticated", False)
            and not session_satisfies_mfa(request, user)
        ):
            logout(request)
        return self.get_response(request)
