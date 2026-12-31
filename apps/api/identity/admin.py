from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from identity.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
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
