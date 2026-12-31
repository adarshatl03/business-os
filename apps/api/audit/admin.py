from django.contrib import admin

from audit.models import AuditEvent
from tenancy.admin import DeniedTenantAdmin


@admin.register(AuditEvent)
class AuditEventAdmin(DeniedTenantAdmin):
    list_display = ("organization", "event", "target_type", "occurred_at", "request_id")
    search_fields = ("event", "target_type", "request_id", "organization__slug")
    readonly_fields = (
        "id",
        "organization",
        "actor",
        "target_type",
        "target_id",
        "event",
        "occurred_at",
        "request_id",
        "before",
        "after",
        "reason",
        "created_at",
    )
