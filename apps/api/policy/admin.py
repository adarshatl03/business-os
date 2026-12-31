from django.contrib import admin

from policy.models import FieldPermission, PermissionPolicy, Role, RoleAssignment, SupportGrant
from tenancy.admin import DeniedTenantAdmin


@admin.register(Role)
class RoleAdmin(DeniedTenantAdmin):
    list_display = ("organization", "key", "name", "is_system", "created_at")
    list_filter = ("is_system", "key")
    search_fields = ("key", "name", "organization__slug")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(DeniedTenantAdmin):
    list_display = ("organization", "membership", "role", "created_at")
    search_fields = ("organization__slug", "role__key")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(PermissionPolicy)
class PermissionPolicyAdmin(DeniedTenantAdmin):
    list_display = ("organization", "role", "scope_type", "action", "effect", "created_at")
    list_filter = ("scope_type", "effect")
    search_fields = ("action", "organization__slug", "role__key")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(FieldPermission)
class FieldPermissionAdmin(DeniedTenantAdmin):
    list_display = ("organization", "role", "field_id", "access", "created_at")
    list_filter = ("access",)
    search_fields = ("organization__slug", "role__key")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(SupportGrant)
class SupportGrantAdmin(DeniedTenantAdmin):
    list_display = ("organization", "operator", "scope", "status", "expires_at", "created_at")
    list_filter = ("status", "scope")
    search_fields = ("organization__slug", "reason")
    readonly_fields = ("id", "created_at", "updated_at")
