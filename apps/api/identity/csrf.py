from __future__ import annotations

from django.http import HttpRequest, JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework.views import APIView


class CsrfProtectedAPIView(APIView):
    @method_decorator(csrf_protect)
    def dispatch(self, request, *args, **kwargs):  # type: ignore[no-untyped-def]
        return super().dispatch(request, *args, **kwargs)


def csrf_failure(request: HttpRequest, reason: str = "") -> JsonResponse:
    request_id = getattr(request, "request_id", "") or request.headers.get("X-Request-Id", "")
    return JsonResponse(
        {
            "error": {
                "code": "FORBIDDEN",
                "message": "CSRF verification failed.",
                "requestId": request_id,
            }
        },
        status=403,
    )
