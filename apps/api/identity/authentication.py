from rest_framework.authentication import SessionAuthentication


class SessionAuthenticationWithChallenge(SessionAuthentication):
    def authenticate_header(self, request) -> str:  # type: ignore[no-untyped-def]
        return "Session"
