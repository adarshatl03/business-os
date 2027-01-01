from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from entities.models import Entity, EntityField, EntityVersion
from tenancy.models import Organization


class EntityRecord(models.Model):
    """Tenant-owned JSONB record pinned to an immutable entity schema version."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="entity_records",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="records",
    )
    schema_version = models.ForeignKey(
        EntityVersion,
        on_delete=models.PROTECT,
        related_name="records",
    )
    data = models.JSONField(default=dict, blank=True)
    record_version = models.PositiveBigIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_entity_records",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_entity_records",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_record_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "entity", "id"],
                name="records_record_org_entity_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(record_version__gte=1),
                name="records_record_version_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "entity", "id"],
                condition=models.Q(deleted_at__isnull=True),
                name="records_active_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.entity_id}:{self.id}"

    def clean(self) -> None:
        super().clean()
        if not isinstance(self.data, dict):
            raise ValidationError({"data": "Record data must be an object."})
        if self.record_version < 1:
            raise ValidationError({"record_version": "Record version must be positive."})
        if self.entity_id:
            entity_org = (
                Entity.objects.filter(pk=self.entity_id)
                .values_list("organization_id", flat=True)
                .first()
            )
            if entity_org != self.organization_id:
                raise ValidationError({"entity": "Entity must belong to the same organization."})
        if self.schema_version_id:
            schema = (
                EntityVersion.objects.filter(pk=self.schema_version_id)
                .values_list("organization_id", "entity_id")
                .first()
            )
            if schema is None or schema[0] != self.organization_id:
                raise ValidationError(
                    {"schema_version": "Schema version must belong to the same organization."}
                )
            if self.entity_id and schema[1] != self.entity_id:
                raise ValidationError(
                    {"schema_version": "Schema version must belong to the same entity."}
                )

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class RecordLink(models.Model):
    """Canonical same-tenant lookup association. JSONB lookup IDs stay denormalized copies."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="record_links",
    )
    source_record = models.ForeignKey(
        EntityRecord,
        on_delete=models.CASCADE,
        related_name="outgoing_links",
    )
    source_entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="outgoing_record_links",
    )
    source_field = models.ForeignKey(
        EntityField,
        on_delete=models.PROTECT,
        related_name="record_links",
    )
    relationship_id = models.UUIDField()
    target_record = models.ForeignKey(
        EntityRecord,
        on_delete=models.PROTECT,
        related_name="incoming_links",
    )
    target_entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="incoming_record_links",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_link_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "source_record", "source_field", "target_record"],
                name="records_link_source_field_target_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "source_record", "source_field"],
                name="records_link_single_target_uniq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "target_record"],
                name="records_link_target_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.source_record_id}:{self.source_field_id}:{self.target_record_id}"

    def clean(self) -> None:
        super().clean()
        if self.source_record_id and self.source_record.organization_id != self.organization_id:
            raise ValidationError({"source_record": "Source record must belong to this tenant."})
        if self.target_record_id and self.target_record.organization_id != self.organization_id:
            raise ValidationError({"target_record": "Target record must belong to this tenant."})
        if self.source_entity_id and self.source_record_id:
            if self.source_record.entity_id != self.source_entity_id:
                raise ValidationError(
                    {"source_entity": "Source entity must match the source record."}
                )
        if self.target_entity_id and self.target_record_id:
            if self.target_record.entity_id != self.target_entity_id:
                raise ValidationError(
                    {"target_entity": "Target entity must match the target record."}
                )
        if self.source_field_id and self.source_field.entity_id != self.source_entity_id:
            raise ValidationError(
                {"source_field": "Source field must belong to the source entity."}
            )
        if self.source_field_id and self.source_field.organization_id != self.organization_id:
            raise ValidationError({"source_field": "Source field must belong to this tenant."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class RecordUniqueValue(models.Model):
    """Transactional uniqueness reservation. JSONB values stay the stored copy."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="record_unique_values",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="record_unique_values",
    )
    field = models.ForeignKey(
        EntityField,
        on_delete=models.PROTECT,
        related_name="record_unique_values",
    )
    record = models.ForeignKey(
        EntityRecord,
        on_delete=models.CASCADE,
        related_name="unique_values",
    )
    canonical_value = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_unique_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "entity", "field", "canonical_value"],
                name="records_unique_entity_field_value_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "record", "field"],
                name="records_unique_record_field_uniq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "record"],
                name="records_unique_record_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.record_id}:{self.field_id}"

    def clean(self) -> None:
        super().clean()
        if self.record_id and self.record.organization_id != self.organization_id:
            raise ValidationError({"record": "Record must belong to this tenant."})
        if self.entity_id and self.record_id and self.record.entity_id != self.entity_id:
            raise ValidationError({"entity": "Entity must match the reserved record."})
        if self.field_id and self.entity_id and self.field.entity_id != self.entity_id:
            raise ValidationError({"field": "Field must belong to the reserved entity."})
        if self.field_id and self.field.organization_id != self.organization_id:
            raise ValidationError({"field": "Field must belong to this tenant."})
        if not isinstance(self.canonical_value, str):
            raise ValidationError({"canonical_value": "Canonical unique values must be text."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class RecordSequence(models.Model):
    """Monotonic auto-number allocator. Gaps are allowed; committed values are never reused."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="record_sequences",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="record_sequences",
    )
    field = models.ForeignKey(
        EntityField,
        on_delete=models.PROTECT,
        related_name="record_sequences",
    )
    next_value = models.PositiveBigIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_sequence_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "entity", "field"],
                name="records_sequence_entity_field_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(next_value__gte=1),
                name="records_sequence_next_value_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.entity_id}:{self.field_id}:{self.next_value}"

    def clean(self) -> None:
        super().clean()
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to this tenant."})
        if self.field_id and self.field.organization_id != self.organization_id:
            raise ValidationError({"field": "Field must belong to this tenant."})
        if self.field_id and self.entity_id and self.field.entity_id != self.entity_id:
            raise ValidationError({"field": "Field must belong to the sequence entity."})
        if self.next_value < 1:
            raise ValidationError({"next_value": "Sequence values must be positive."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class IdempotencyReceipt(models.Model):
    """Committed command receipt. Replay re-renders the authorized resource."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="idempotency_receipts",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="idempotency_receipts",
    )
    operation = models.CharField(max_length=64)
    key = models.CharField(max_length=128)
    request_hash = models.CharField(max_length=64)
    resource_type = models.CharField(max_length=64)
    resource_id = models.UUIDField()
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_idempotency_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "actor", "operation", "key"],
                name="records_idempotency_scope_key_uniq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "expires_at"],
                name="records_idempotency_expiry_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.operation}:{self.key}"

    def clean(self) -> None:
        super().clean()
        if not self.key:
            raise ValidationError({"key": "Idempotency keys cannot be blank."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class RecordRevision(models.Model):
    """Append-only record snapshot. History APIs re-apply current field masks."""

    class Event(models.TextChoices):
        CREATE = "create", "Create"
        UPDATE = "update", "Update"
        DELETE = "delete", "Delete"
        RESTORE = "restore", "Restore"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="record_revisions",
    )
    record = models.ForeignKey(
        EntityRecord,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="record_revisions",
    )
    schema_version = models.ForeignKey(
        EntityVersion,
        on_delete=models.PROTECT,
        related_name="record_revisions",
    )
    record_version = models.PositiveBigIntegerField()
    event = models.CharField(max_length=16, choices=Event.choices)
    snapshot = models.JSONField(default=dict)
    diff = models.JSONField(default=dict)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="record_revisions",
    )
    audit_event = models.ForeignKey(
        "audit.AuditEvent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="record_revisions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_revision_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "record", "record_version"],
                name="records_revision_record_version_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(record_version__gte=1),
                name="records_revision_version_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "record", "record_version"],
                name="records_revision_record_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.record_id}:{self.record_version}"

    def clean(self) -> None:
        super().clean()
        if not isinstance(self.snapshot, dict) or not isinstance(self.diff, dict):
            raise ValidationError({"snapshot": "Revision snapshot and diff must be objects."})
        if self.record_version < 1:
            raise ValidationError({"record_version": "Record version must be positive."})
        if self.record_id and self.record.organization_id != self.organization_id:
            raise ValidationError({"record": "Record must belong to this tenant."})
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to this tenant."})
        if self.record_id and self.entity_id and self.record.entity_id != self.entity_id:
            raise ValidationError({"entity": "Revision entity must match the record entity."})
        if self.schema_version_id and self.schema_version.organization_id != self.organization_id:
            raise ValidationError({"schema_version": "Schema version must belong to this tenant."})
        if self.audit_event_id and self.audit_event.organization_id != self.organization_id:
            raise ValidationError({"audit_event": "Audit event must belong to this tenant."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        if not self._state.adding:
            raise ValidationError({"id": "Record revisions cannot be modified."})
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs) -> tuple[int, dict[str, int]]:  # type: ignore[no-untyped-def]
        raise ValidationError({"id": "Record revisions cannot be deleted."})


class SavedFilter(models.Model):
    """Owner-scoped saved query. The filter grants no extra record access."""

    FORMAT_VERSION = 1

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="saved_filters",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="saved_filters",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_filters",
    )
    schema_version = models.ForeignKey(
        EntityVersion,
        on_delete=models.PROTECT,
        related_name="saved_filters",
    )
    name = models.CharField(max_length=120)
    format_version = models.PositiveSmallIntegerField(default=FORMAT_VERSION)
    query = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_savedfilter_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "entity", "owner", "name"],
                name="records_savedfilter_owner_name_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(format_version=1),
                name="records_savedfilter_format_v1",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="records_savedfilter_name_present",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.name = self.name.strip()
        if not self.name:
            raise ValidationError({"name": "Enter a filter name."})
        if not isinstance(self.query, dict):
            raise ValidationError({"query": "Saved filter query must be an object."})
        if self.format_version != self.FORMAT_VERSION:
            raise ValidationError({"format_version": "Unsupported saved filter version."})
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to this tenant."})
        if self.schema_version_id and self.schema_version.entity_id != self.entity_id:
            raise ValidationError({"schema_version": "Schema version must belong to this entity."})
        if self.schema_version_id and self.schema_version.organization_id != self.organization_id:
            raise ValidationError({"schema_version": "Schema version must belong to this tenant."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class ImportPreview(models.Model):
    """Actor-owned staged import. Preview never creates or updates records."""

    class Status(models.TextChoices):
        PREVIEW = "preview", "Preview"

    class SourceFormat(models.TextChoices):
        CSV = "csv", "CSV"
        XLSX = "xlsx", "XLSX"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="import_previews",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="import_previews",
    )
    schema_version = models.ForeignKey(
        EntityVersion,
        on_delete=models.PROTECT,
        related_name="import_previews",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="import_previews",
    )
    filename = models.CharField(max_length=255)
    source_format = models.CharField(max_length=8, choices=SourceFormat.choices)
    encoding = models.CharField(max_length=32, blank=True, default="")
    headers = models.JSONField(default=list)
    rows = models.JSONField(default=list)
    mapping = models.JSONField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PREVIEW)
    byte_size = models.PositiveIntegerField()
    row_count = models.PositiveIntegerField()
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_importpreview_org_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status="preview"),
                name="records_importpreview_status_preview",
            ),
            models.CheckConstraint(
                condition=models.Q(source_format__in=["csv", "xlsx"]),
                name="records_importpreview_format_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(filename=""),
                name="records_importpreview_filename_present",
            ),
            models.CheckConstraint(
                condition=models.Q(byte_size__gte=1),
                name="records_importpreview_byte_size_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "actor", "expires_at"],
                name="records_imprev_actor_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.filename = self.filename.strip()
        if not self.filename:
            raise ValidationError({"filename": "Enter an import filename."})
        if self.status != self.Status.PREVIEW:
            raise ValidationError({"status": "Import previews cannot be committed yet."})
        if self.source_format not in self.SourceFormat.values:
            raise ValidationError({"source_format": "Import format must be CSV or XLSX."})
        if not isinstance(self.headers, list) or not self.headers:
            raise ValidationError({"headers": "Import headers must be a non-empty list."})
        if any(not isinstance(header, str) or not header.strip() for header in self.headers):
            raise ValidationError({"headers": "Import headers must be non-empty strings."})
        if len(set(self.headers)) != len(self.headers):
            raise ValidationError({"headers": "Import headers must be unique."})
        if not isinstance(self.rows, list):
            raise ValidationError({"rows": "Import rows must be a list."})
        if self.row_count != len(self.rows):
            raise ValidationError({"row_count": "Import row count must match stored rows."})
        width = len(self.headers)
        for row in self.rows:
            if not isinstance(row, list) or len(row) != width:
                raise ValidationError({"rows": "Import rows must match the header width."})
            if any(not isinstance(cell, str) for cell in row):
                raise ValidationError({"rows": "Import cells must be strings."})
        if self.mapping is not None and not isinstance(self.mapping, dict):
            raise ValidationError({"mapping": "Import mapping must be an object."})
        if self.byte_size < 1:
            raise ValidationError({"byte_size": "Import size must be positive."})
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to this tenant."})
        if self.schema_version_id and self.schema_version.entity_id != self.entity_id:
            raise ValidationError({"schema_version": "Schema version must belong to this entity."})
        if self.schema_version_id and self.schema_version.organization_id != self.organization_id:
            raise ValidationError({"schema_version": "Schema version must belong to this tenant."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class ImportJob(models.Model):
    """Durable tenant-scoped import commit. Progress is stored after every bounded batch."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCEL_REQUESTED = "cancel_requested", "Cancel requested"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="import_jobs",
    )
    preview = models.ForeignKey(
        ImportPreview,
        on_delete=models.PROTECT,
        related_name="jobs",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="import_jobs",
    )
    schema_version = models.ForeignKey(
        EntityVersion,
        on_delete=models.PROTECT,
        related_name="import_jobs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="import_jobs",
    )
    mapping = models.JSONField(default=dict)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    batch_size = models.PositiveIntegerField()
    row_count = models.PositiveIntegerField()
    next_row_index = models.PositiveIntegerField(default=0)
    processed_count = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)
    created_record_ids = models.JSONField(default=list, blank=True)
    last_error = models.CharField(max_length=255, blank=True, default="")
    idempotency_key = models.CharField(max_length=128)
    request_hash = models.CharField(max_length=64)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_impjob_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "preview"],
                name="records_impjob_preview_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "actor", "idempotency_key"],
                name="records_impjob_idem_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "queued",
                        "running",
                        "succeeded",
                        "failed",
                        "cancel_requested",
                        "cancelled",
                    ]
                ),
                name="records_impjob_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(batch_size__gte=1),
                name="records_impjob_batch_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(idempotency_key=""),
                name="records_impjob_idem_present",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "status", "created_at"],
                name="records_impjob_status_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.status not in self.Status.values:
            raise ValidationError({"status": "Import job status is invalid."})
        if self.batch_size < 1:
            raise ValidationError({"batch_size": "Import batch size must be positive."})
        if not self.idempotency_key:
            raise ValidationError({"idempotency_key": "Import commit idempotency key is required."})
        if not isinstance(self.mapping, dict):
            raise ValidationError({"mapping": "Import mapping must be an object."})
        if not isinstance(self.created_record_ids, list):
            raise ValidationError({"created_record_ids": "Created record IDs must be a list."})
        if self.preview_id and self.preview.organization_id != self.organization_id:
            raise ValidationError({"preview": "Import preview must belong to this tenant."})
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to this tenant."})
        if self.schema_version_id and self.schema_version.entity_id != self.entity_id:
            raise ValidationError({"schema_version": "Schema version must belong to this entity."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class ExportArtifact(models.Model):
    """Actor-owned export ticket. Download regenerates CSV under current grants."""

    class Status(models.TextChoices):
        SUCCEEDED = "succeeded", "Succeeded"
        EXPIRED = "expired", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="export_artifacts",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="export_artifacts",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="export_artifacts",
    )
    request = models.JSONField(default=dict)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUCCEEDED)
    row_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="records_expart_org_id_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["succeeded", "expired"]),
                name="records_expart_status_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "expires_at"],
                name="records_expart_expiry_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.status not in self.Status.values:
            raise ValidationError({"status": "Export artifact status is invalid."})
        if not isinstance(self.request, dict):
            raise ValidationError({"request": "Export request must be an object."})
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to this tenant."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)
