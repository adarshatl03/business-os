from __future__ import annotations

from collections.abc import Callable

from django.db import transaction
from django.http import HttpRequest, HttpResponse

from tenancy.db_context import clear_db_tenant_context, set_db_tenant_id, set_db_user_id

NO_DB_CONTEXT_PATHS = {"/api/v1/health", "/api/v1/schema"}


class TenantDatabaseContextMiddleware:
    """Bind transaction-local RLS settings for the request and clear them afterwards."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path in NO_DB_CONTEXT_PATHS:
            return self.get_response(request)
        with transaction.atomic():
            user = getattr(request, "user", None)
            if user is not None and getattr(user, "is_authenticated", False):
                set_db_user_id(user.pk)
            else:
                set_db_user_id(None)
            set_db_tenant_id(None)
            try:
                return self.get_response(request)
            finally:
                clear_db_tenant_context()
