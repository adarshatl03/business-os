from django.apps import AppConfig


class IdentityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "identity"

    def ready(self) -> None:
        from django.contrib import admin
        from django.contrib.auth.models import Group

        from identity import schema  # noqa: F401

        if admin.site.is_registered(Group):
            admin.site.unregister(Group)
