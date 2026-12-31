from django.contrib import admin

from entities.models import Entity, EntityField, EntityVersion
from tenancy.admin import DeniedTenantAdmin


@admin.register(Entity)
class EntityAdmin(DeniedTenantAdmin):
    list_display = ("organization", "application", "alias", "name", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("alias", "name", "organization__slug")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(EntityVersion)
class EntityVersionAdmin(DeniedTenantAdmin):
    list_display = ("organization", "entity", "sequence", "checksum", "published_at")
    search_fields = ("checksum", "organization__slug")
    readonly_fields = ("id", "created_at")


@admin.register(EntityField)
class EntityFieldAdmin(DeniedTenantAdmin):
    list_display = (
        "organization",
        "entity",
        "alias",
        "label",
        "field_type",
        "status",
        "sort_order",
        "created_at",
    )
    list_filter = ("status", "field_type")
    search_fields = ("alias", "label", "organization__slug")
    readonly_fields = ("id", "created_at", "updated_at")
