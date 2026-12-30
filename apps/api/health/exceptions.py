import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("businessos.error")


def _request_id(context) -> str:
    request = context.get("request")
    if request is None:
        return ""
    return getattr(request, "request_id", "") or request.headers.get("X-Request-Id", "")


def safe_exception_handler(exc, context):
    response = exception_handler(exc, context)
    request_id = _request_id(context)
    if response is None:
        logger.exception(
            "unhandled exception",
            extra={"request_id": request_id},
        )
        return Response(
            {
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred.",
                    "requestId": request_id,
                }
            },
            status=500,
        )

    code = "VALIDATION_FAILED" if response.status_code == 400 else "REQUEST_FAILED"
    if response.status_code == 401:
        code = "AUTH_REQUIRED"
    elif response.status_code == 403:
        code = "FORBIDDEN"
    elif response.status_code == 404:
        code = "NOT_FOUND"
    elif response.status_code == 405:
        code = "METHOD_NOT_ALLOWED"

    detail = response.data
    message = "The request could not be completed."
    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
    response.data = {
        "error": {
            "code": code,
            "message": message,
            "requestId": request_id,
        }
    }
    return response
