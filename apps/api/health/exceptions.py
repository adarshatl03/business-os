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
    default_code = str(getattr(exc, "default_code", "") or "")
    if default_code == "TENANT_CONTEXT_INVALID":
        code = "TENANT_CONTEXT_INVALID"
    elif default_code == "mfa_already_enabled":
        code = "MFA_ALREADY_ENABLED"
    elif default_code == "UNIQUE_CONFLICT":
        code = "UNIQUE_CONFLICT"
    elif default_code == "DRAFT_INVALID":
        code = "DRAFT_INVALID"
    if response.status_code == 401:
        code = "AUTH_REQUIRED"
    elif response.status_code == 403:
        code = "FORBIDDEN"
    elif response.status_code == 404:
        code = "NOT_FOUND"
    elif response.status_code == 405:
        code = "METHOD_NOT_ALLOWED"
    elif response.status_code == 409:
        code = default_code.upper() if default_code else "UNIQUE_CONFLICT"
    elif response.status_code == 429:
        code = "RATE_LIMITED"

    detail = response.data
    message = "The request could not be completed."
    fields: list[dict[str, str]] = []
    issues = None
    if isinstance(detail, dict) and "issues" in detail:
        issues = detail.get("issues")
        detail = {key: value for key, value in detail.items() if key != "issues"}
    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
    elif isinstance(detail, dict):
        message = "Please correct the highlighted fields."
        for field, errors in detail.items():
            if field == "non_field_errors":
                continue
            if isinstance(errors, list) and errors:
                message_text = str(errors[0])
                fields.append(
                    {
                        "field": str(field),
                        "fieldId": str(field),
                        "code": (
                            "REQUIRED"
                            if message_text == "This field is required."
                            else "INVALID_FORMAT"
                        ),
                        "message": message_text,
                    }
                )
            elif errors:
                fields.append(
                    {
                        "field": str(field),
                        "fieldId": str(field),
                        "code": "INVALID_FORMAT",
                        "message": str(errors),
                    }
                )
    error = {
        "code": code,
        "message": message,
        "requestId": request_id,
    }
    if fields:
        error["fields"] = fields
    if issues:
        error["issues"] = issues
    response.data = {"error": error}
    return response
