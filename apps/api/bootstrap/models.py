from django.db import models


class EnvironmentSeed(models.Model):
    """Local environment marker. Not tenant business data."""

    key = models.SlugField(unique=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.key
