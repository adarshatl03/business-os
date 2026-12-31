from django.contrib import admin

from tenancy.models import (
    Invitation,
    Membership,
    Organization,
    OrganizationDeletionRequest,
    Workspace,
)


class DeniedTenantAdmin(admin.ModelAdmin):
    """Tenant rows stay behind membership-checked APIs until reviewed operator routes exist."""

    def has_module_permission(self, request) -> bool:  # type: ignore[no-untyped-def]
        return False

    def has_view_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False

    def has_add_permission(self, request) -> bool:  # type: ignore[no-untyped-def]
        return False

    def has_change_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False

    def has_delete_permission(self, request, obj=None) -> bool:  # type: ignore[no-untyped-def]
        return False


@admin.register(Organization)
class OrganizationAdmin(DeniedTenantAdmin):
    list_display = ("slug", "name", "status", "timezone", "policy_revision", "created_at")
    list_filter = ("status",)
    search_fields = ("slug", "name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Workspace)
class WorkspaceAdmin(DeniedTenantAdmin):
    list_display = ("name", "organization", "is_default", "created_at")
    list_filter = ("is_default",)
    search_fields = ("name", "organization__slug")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Membership)
class MembershipAdmin(DeniedTenantAdmin):
    list_display = ("organization", "user", "role", "status", "created_at")
    list_filter = ("role", "status")
    search_fields = ("organization__slug", "user__email")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Invitation)
class InvitationAdmin(DeniedTenantAdmin):
    list_display = ("organization", "email", "role", "status", "expires_at", "created_at")
    list_filter = ("status", "role")
    search_fields = ("email", "organization__slug")
    readonly_fields = ("id", "token_digest", "created_at", "updated_at")
    exclude = ()


@admin.register(OrganizationDeletionRequest)
class OrganizationDeletionRequestAdmin(DeniedTenantAdmin):
    list_display = ("organization", "requested_by", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("organization__slug", "requested_by__email")
    readonly_fields = ("id", "organization", "requested_by", "status", "created_at", "updated_at")
