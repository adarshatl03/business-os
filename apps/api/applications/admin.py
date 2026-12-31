from django.contrib import admin

from applications.models import (
    Application,
    ApplicationVersion,
    NavigationItem,
    SchemaMigrationRun,
)
from tenancy.admin import DeniedTenantAdmin


@admin.register(Application)
class ApplicationAdmin(DeniedTenantAdmin):
    list_display = ("organization", "slug", "name", "status", "draft_revision", "created_at")
    list_filter = ("status",)
    search_fields = ("slug", "name", "organization__slug")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(ApplicationVersion)
class ApplicationVersionAdmin(DeniedTenantAdmin):
    list_display = ("organization", "application", "sequence", "checksum", "published_at")
    search_fields = ("checksum", "organization__slug", "application__slug")
    readonly_fields = ("id", "created_at")


@admin.register(NavigationItem)
class NavigationItemAdmin(DeniedTenantAdmin):
    list_display = ("organization", "application", "label", "sort_order", "created_at")
    search_fields = ("label", "organization__slug", "application__slug")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(SchemaMigrationRun)
class SchemaMigrationRunAdmin(DeniedTenantAdmin):
    list_display = ("organization", "application", "status", "progress", "started_at")
    list_filter = ("status",)
    search_fields = ("organization__slug", "application__slug")
    readonly_fields = ("id", "created_at", "started_at", "finished_at")
