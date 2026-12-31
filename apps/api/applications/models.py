from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from applications.snapshot import validate_application_manifest
from tenancy.models import Organization, Workspace
from tenancy.slugs import SLUG_MAX_LENGTH, normalize_slug


class Application(models.Model):
    """Tenant-owned application. Draft metadata stays distinct from published versions."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        UNPUBLISHED = "unpublished", "Unpublished"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="applications",
    )
    workspace = models.ForeignKey(
        Workspace,
        on_delete=models.CASCADE,
        related_name="applications",
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=SLUG_MAX_LENGTH)
    description = models.TextField(blank=True, default="")
    icon = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    draft_revision = models.PositiveIntegerField(default=1)
    active_version = models.ForeignKey(
        "ApplicationVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_for_applications",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="applications_app_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "slug"],
                name="applications_app_org_slug_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["draft", "published", "unpublished", "archived"],
                ),
                name="applications_app_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(draft_revision__gte=1),
                name="applications_app_draft_revision_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="applications_app_name_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(slug=""),
                name="applications_app_slug_present",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="published", active_version__isnull=False)
                    | ~models.Q(status="published")
                ),
                name="applications_app_published_has_version",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="draft", active_version__isnull=True)
                    | ~models.Q(status="draft")
                ),
                name="applications_app_draft_has_no_version",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.slug}"

    def clean(self) -> None:
        super().clean()
        self.name = self.name.strip()
        self.slug = normalize_slug(self.slug)
        self.description = self.description.strip()
        self.icon = self.icon.strip()
        if not self.name:
            raise ValidationError({"name": "Enter an application name."})
        if self.workspace_id and self.workspace.organization_id != self.organization_id:
            raise ValidationError({"workspace": "Workspace must belong to the same organization."})
        if self.active_version_id:
            if self.active_version.organization_id != self.organization_id:
                raise ValidationError(
                    {"active_version": "Active version must belong to the same organization."}
                )
            if self.active_version.application_id != self.id:
                raise ValidationError(
                    {"active_version": "Active version must belong to this application."}
                )
        if self.status == self.Status.PUBLISHED and self.active_version_id is None:
            raise ValidationError({"active_version": "A published application needs a version."})
        if self.status == self.Status.DRAFT and self.active_version_id is not None:
            raise ValidationError(
                {"active_version": "A draft application has no published version."}
            )

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.name = self.name.strip()
        self.slug = normalize_slug(self.slug)
        self.description = self.description.strip()
        self.icon = self.icon.strip()
        super().save(*args, **kwargs)


class ApplicationVersion(models.Model):
    """Immutable published snapshot. Corrections create a new sequence, not a rewrite."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="application_versions",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    sequence = models.PositiveIntegerField()
    source_draft_revision = models.PositiveIntegerField(default=1)
    manifest = models.JSONField(default=dict, blank=True)
    checksum = models.CharField(max_length=128)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_application_versions",
    )
    published_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="applications_version_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "application", "id"],
                name="applications_version_org_app_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["application", "sequence"],
                name="applications_version_app_sequence_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(sequence__gte=1),
                name="applications_version_sequence_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(source_draft_revision__gte=1),
                name="applications_version_source_draft_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(checksum=""),
                name="applications_version_checksum_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.application_id}:{self.sequence}"

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        if not self._state.adding:
            raise ValidationError({"id": "Published application versions cannot be modified."})
        self.checksum = self.checksum.strip()
        self.manifest = validate_application_manifest(
            self.manifest,
            application_id=self.application_id,
            application_version_id=self.id,
        )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs) -> tuple[int, dict[str, int]]:  # type: ignore[no-untyped-def]
        raise ValidationError({"id": "Published application versions cannot be deleted."})

    def clean(self) -> None:
        super().clean()
        self.checksum = self.checksum.strip()
        if not self.checksum:
            raise ValidationError({"checksum": "Enter a version checksum."})
        self.manifest = validate_application_manifest(
            self.manifest,
            application_id=self.application_id,
            application_version_id=self.id,
        )
        if self.application_id and self.application.organization_id != self.organization_id:
            raise ValidationError(
                {"application": "Application must belong to the same organization."}
            )


class NavigationItem(models.Model):
    """Draft navigation entry. Entity IDs must belong to this application; view IDs wait on E15."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="navigation_items",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="navigation_items",
    )
    label = models.CharField(max_length=120)
    sort_order = models.PositiveIntegerField(default=0)
    target_entity_id = models.UUIDField(null=True, blank=True)
    target_view_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="applications_nav_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["application", "sort_order"],
                name="applications_nav_app_order_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(label=""),
                name="applications_nav_label_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.application_id}:{self.sort_order}:{self.label}"

    def clean(self) -> None:
        super().clean()
        self.label = self.label.strip()
        if not self.label:
            raise ValidationError({"label": "Enter a navigation label."})
        if self.application_id and self.application.organization_id != self.organization_id:
            raise ValidationError(
                {"application": "Application must belong to the same organization."}
            )

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.label = self.label.strip()
        super().save(*args, **kwargs)


class SchemaMigrationPreview(models.Model):
    """Read-only dry-run snapshot. Approval does not publish or rewrite records."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="schema_migration_previews",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="schema_migration_previews",
    )
    draft_revision = models.PositiveIntegerField()
    report = models.JSONField(default=dict, blank=True)
    checksum = models.CharField(max_length=128)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_schema_migration_previews",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_schema_migration_previews",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="applications_migpreview_org_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(draft_revision__gte=1),
                name="applications_migpreview_draft_revision_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(checksum=""),
                name="applications_migpreview_checksum_present",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.application_id and self.application.organization_id != self.organization_id:
            raise ValidationError(
                {"application": "Application must belong to the same organization."}
            )


class SchemaMigrationRun(models.Model):
    """Execute attempt history. Failed attempts survive the rolled-back publish transaction."""

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="schema_migration_runs",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="schema_migration_runs",
    )
    preview = models.ForeignKey(
        SchemaMigrationPreview,
        on_delete=models.CASCADE,
        related_name="runs",
    )
    draft_revision = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RUNNING)
    progress = models.PositiveIntegerField(default=0)
    executed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="executed_schema_migration_runs",
    )
    previewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="previewed_schema_migration_runs",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_schema_migration_runs",
    )
    source_version_id = models.UUIDField(null=True, blank=True)
    published_version_id = models.UUIDField(null=True, blank=True)
    impacted_record_count = models.PositiveIntegerField(default=0)
    invalid_row_count = models.PositiveIntegerField(default=0)
    scanned_record_count = models.PositiveIntegerField(default=0)
    failure_code = models.CharField(max_length=64, blank=True, default="")
    failure_message = models.CharField(max_length=240, blank=True, default="")
    reconciliation = models.JSONField(default=dict, blank=True)
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="applications_migrun_org_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(draft_revision__gte=1),
                name="applications_migrun_draft_revision_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["running", "succeeded", "failed"]),
                name="applications_migrun_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(progress__gte=0) & models.Q(progress__lte=100),
                name="applications_migrun_progress_range",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.failure_code = self.failure_code.strip()
        self.failure_message = self.failure_message.strip()
        if self.application_id and self.application.organization_id != self.organization_id:
            raise ValidationError(
                {"application": "Application must belong to the same organization."}
            )
        if self.preview_id:
            if self.preview.organization_id != self.organization_id:
                raise ValidationError({"preview": "Preview must belong to the same organization."})
            if self.application_id and self.preview.application_id != self.application_id:
                raise ValidationError({"preview": "Preview must belong to this application."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.failure_code = self.failure_code.strip()
        self.failure_message = self.failure_message.strip()
        super().save(*args, **kwargs)
