from __future__ import annotations

import logging
import re
import secrets
import time
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{8,128}$")
logger = logging.getLogger("businessos.request")


def resolve_request_id(raw_value: str | None) -> str:
    if raw_value and REQUEST_ID_PATTERN.fullmatch(raw_value):
        return raw_value
    return secrets.token_hex(16)


class RequestIdMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        from audit.context import remember_request_id
        from tenancy.scope import remember_validated_tenant

        remember_validated_tenant(None)
        request_id = resolve_request_id(request.headers.get("X-Request-Id"))
        remember_request_id(request_id)
        request.request_id = request_id  # type: ignore[attr-defined]
        started = time.monotonic()
        response = self.get_response(request)
        response["X-Request-Id"] = request_id
        duration_ms = round((time.monotonic() - started) * 1000, 2)
        from tenancy.scope import current_validated_tenant

        organization_id = current_validated_tenant()
        logger.info(
            "request completed requestId=%s method=%s path=%s status=%s "
            "durationMs=%s organizationId=%s",
            request_id,
            request.method,
            request.path,
            response.status_code,
            duration_ms,
            organization_id or "-",
            extra={
                "request_id": request_id,
                "http_method": request.method,
                "http_path": request.path,
                "http_status": response.status_code,
                "duration_ms": duration_ms,
                "organization_id": organization_id,
            },
        )
        remember_validated_tenant(None)
        remember_request_id(None)
        return response
