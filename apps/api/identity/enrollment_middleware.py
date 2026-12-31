from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse, JsonResponse

from identity.enrollment import (
    ENROLLMENT_REQUIRED_MESSAGE,
    path_allowed_during_enrollment,
    privileged_enrollment_incomplete,
)


class PrivilegedMfaEnrollmentMiddleware:
    """Keep unenrolled privileged sessions on account enrollment and logout paths."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        user = getattr(request, "user", None)
        if privileged_enrollment_incomplete(user) and not path_allowed_during_enrollment(
            request.path
        ):
            request_id = getattr(request, "request_id", "") or request.headers.get(
                "X-Request-Id", ""
            )
            if request.path.startswith("/api/"):
                return JsonResponse(
                    {
                        "error": {
                            "code": "MFA_ENROLLMENT_REQUIRED",
                            "message": ENROLLMENT_REQUIRED_MESSAGE,
                            "requestId": request_id,
                        }
                    },
                    status=403,
                )
            return HttpResponse(ENROLLMENT_REQUIRED_MESSAGE, status=403)
        return self.get_response(request)
