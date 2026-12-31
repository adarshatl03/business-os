from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from applications.models import Application
from entities.models import Entity
from tenancy.models import Organization
from tenancy.slugs import SLUG_MAX_LENGTH, normalize_slug


class Form(models.Model):
    """Tenant-owned form identity. Layout lives on the form, not the entity schema."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="forms",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="forms",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="forms",
    )
    name = models.CharField(max_length=120)
    alias = models.SlugField(max_length=SLUG_MAX_LENGTH)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    draft_revision = models.PositiveIntegerField(default=1)
    draft_definition = models.JSONField(default=dict, blank=True)
    active_version = models.ForeignKey(
        "FormVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_for_forms",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="forms_form_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "application", "id"],
                name="forms_form_org_app_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["entity", "alias"],
                name="forms_form_entity_alias_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "archived"]),
                name="forms_form_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(draft_revision__gte=1),
                name="forms_form_draft_revision_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="forms_form_name_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(alias=""),
                name="forms_form_alias_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.entity_id}:{self.alias}"

    def clean(self) -> None:
        super().clean()
        self.name = self.name.strip()
        self.alias = normalize_slug(self.alias)
        if not self.name:
            raise ValidationError({"name": "Enter a form name."})
        if self.application_id and self.application.organization_id != self.organization_id:
            raise ValidationError(
                {"application": "Application must belong to the same organization."}
            )
        if self.entity_id:
            if self.entity.organization_id != self.organization_id:
                raise ValidationError({"entity": "Entity must belong to the same organization."})
            if self.application_id and self.entity.application_id != self.application_id:
                raise ValidationError({"entity": "Entity must belong to this application."})
        if self.active_version_id:
            if self.active_version.organization_id != self.organization_id:
                raise ValidationError(
                    {"active_version": "Active version must belong to the same organization."}
                )
            if self.active_version.form_id != self.id:
                raise ValidationError(
                    {"active_version": "Active version must belong to this form."}
                )
        if self.entity_id and self.organization_id:
            from forms.schema import validate_form_definition

            self.draft_definition = validate_form_definition(
                self.draft_definition,
                organization=self.organization,
                entity=self.entity,
                form_id=self.id,
            )

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.name = self.name.strip()
        self.alias = normalize_slug(self.alias)
        self.full_clean()
        super().save(*args, **kwargs)


class FormVersion(models.Model):
    """Immutable published form layout snapshot."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="form_versions",
    )
    form = models.ForeignKey(
        Form,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    sequence = models.PositiveIntegerField()
    schema = models.JSONField(default=dict, blank=True)
    checksum = models.CharField(max_length=128)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_form_versions",
    )
    published_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="forms_version_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "form", "id"],
                name="forms_version_org_form_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["form", "sequence"],
                name="forms_version_form_sequence_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(sequence__gte=1),
                name="forms_version_sequence_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(checksum=""),
                name="forms_version_checksum_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.form_id}:{self.sequence}"

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        if not self._state.adding:
            raise ValidationError({"id": "Published form versions cannot be modified."})
        self.checksum = self.checksum.strip()
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs) -> tuple[int, dict[str, int]]:  # type: ignore[no-untyped-def]
        raise ValidationError({"id": "Published form versions cannot be deleted."})

    def clean(self) -> None:
        super().clean()
        self.checksum = self.checksum.strip()
        if not self.checksum:
            raise ValidationError({"checksum": "Enter a version checksum."})
        if not isinstance(self.schema, dict):
            raise ValidationError({"schema": "Schema must be an object."})
        if self.form_id and self.form.organization_id != self.organization_id:
            raise ValidationError({"form": "Form must belong to the same organization."})
        if self.form_id:
            from forms.layout import parse_form_definition

            self.schema = parse_form_definition(
                self.schema,
                form_id=self.form_id,
                entity_id=self.form.entity_id,
            )
