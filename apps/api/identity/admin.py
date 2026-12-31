from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from identity.models import User


class DeniedUserAdmin(DjangoUserAdmin):
    """Account rows stay behind reviewed operator routes until support grants exist."""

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


@admin.register(User)
class UserAdmin(DeniedUserAdmin):
    ordering = ("email",)
    list_display = ("email", "state", "is_staff", "is_superuser", "created_at")
    list_filter = ("state", "is_staff", "is_superuser")
    search_fields = ("email",)
    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
        "last_login",
        "mfa_enabled",
        "mfa_confirmed_at",
    )
    fieldsets = (
        (None, {"fields": ("id", "email", "password")}),
        ("Account", {"fields": ("state", "email_verified_at", "mfa_enabled", "mfa_confirmed_at")}),
        ("Permissions", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Timestamps", {"fields": ("last_login", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "password1", "password2", "state", "is_staff", "is_superuser"),
            },
        ),
    )
    filter_horizontal = ("groups", "user_permissions")
