from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from tenancy.models import Organization


class AuditEvent(models.Model):
    """Append-only tenant audit row. Runtime updates are rejected in E07-10."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="audit_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    target_type = models.CharField(max_length=64)
    target_id = models.UUIDField()
    event = models.CharField(max_length=64)
    occurred_at = models.DateTimeField()
    request_id = models.CharField(max_length=128)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    reason = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="audit_event_org_id_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(target_type=""),
                name="audit_event_target_type_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(event=""),
                name="audit_event_event_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(request_id=""),
                name="audit_event_request_id_present",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "occurred_at"],
                name="audit_event_org_occurred_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.event}:{self.target_id}"

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        if not self._state.adding:
            raise ValidationError({"id": "Audit events cannot be modified."})
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs) -> tuple[int, dict[str, int]]:  # type: ignore[no-untyped-def]
        raise ValidationError({"id": "Audit events cannot be deleted."})

    def clean(self) -> None:
        super().clean()
        self.target_type = self.target_type.strip()
        self.event = self.event.strip()
        self.request_id = self.request_id.strip()
        self.reason = self.reason.strip()
        if not self.target_type:
            raise ValidationError({"target_type": "Enter a target type."})
        if not self.event:
            raise ValidationError({"event": "Enter an event."})
        if not self.request_id:
            raise ValidationError({"request_id": "Enter a request ID."})
        if not isinstance(self.before, dict) or not isinstance(self.after, dict):
            raise ValidationError({"before": "Audit details must be objects."})
