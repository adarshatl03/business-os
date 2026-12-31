from rest_framework.authentication import SessionAuthentication

from identity.mfa_session import session_satisfies_mfa


class SessionAuthenticationWithChallenge(SessionAuthentication):
    def authenticate_header(self, request) -> str:  # type: ignore[no-untyped-def]
        return "Session"

    def authenticate(self, request):  # type: ignore[no-untyped-def]
        authenticated = super().authenticate(request)
        if authenticated is None:
            return None
        user, auth = authenticated
        if not session_satisfies_mfa(request, user):
            return None
        return user, auth
