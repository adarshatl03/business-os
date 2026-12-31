from django.contrib import admin

from bootstrap.models import EnvironmentSeed


@admin.register(EnvironmentSeed)
class EnvironmentSeedAdmin(admin.ModelAdmin):
    """Local seed markers are not an operator data browser."""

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
