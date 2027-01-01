from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from entities.attachment_fields import normalize_attachment_configuration
from entities.models import EntityField
from records.models import EntityRecord
from tenancy.models import Organization

OBJECT_KEY_MAX_LENGTH = 512
FILENAME_MAX_LENGTH = 255
CHECKSUM_MAX_LENGTH = 128
CONTENT_TYPE_MAX_LENGTH = 127


def validate_object_key(value: str) -> str:
    key = value.strip()
    if not key or len(key) > OBJECT_KEY_MAX_LENGTH:
        raise ValidationError({"object_key": "Enter a generated object key."})
    if key.startswith("/") or "\\" in key or ".." in key.split("/"):
        raise ValidationError({"object_key": "Enter a generated object key."})
    return key


class StoredFile(models.Model):
    """Tenant-owned private file metadata. Object bytes stay in private storage."""

    class Classification(models.TextChoices):
        STANDARD = "standard", "Standard"
        SENSITIVE = "sensitive", "Sensitive"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        UPLOADED = "uploaded", "Uploaded"
        QUARANTINED = "quarantined", "Quarantined"
        READY = "ready", "Ready"
        REJECTED = "rejected", "Rejected"
        DELETED = "deleted", "Deleted"

    class ScanStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        CLEAN = "clean", "Clean"
        INFECTED = "infected", "Infected"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="stored_files",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_files",
    )
    object_key = models.CharField(max_length=OBJECT_KEY_MAX_LENGTH)
    original_filename = models.CharField(max_length=FILENAME_MAX_LENGTH)
    content_type = models.CharField(max_length=CONTENT_TYPE_MAX_LENGTH, blank=True, default="")
    classification = models.CharField(
        max_length=16,
        choices=Classification.choices,
        default=Classification.STANDARD,
    )
    size_bytes = models.PositiveBigIntegerField(default=0)
    checksum = models.CharField(max_length=CHECKSUM_MAX_LENGTH, blank=True, default="")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    scan_status = models.CharField(
        max_length=16,
        choices=ScanStatus.choices,
        default=ScanStatus.PENDING,
    )
    retain_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="files_storedfile_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["object_key"],
                name="files_storedfile_object_key_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    classification__in=["standard", "sensitive"],
                ),
                name="files_storedfile_classification_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "pending",
                        "uploaded",
                        "quarantined",
                        "ready",
                        "rejected",
                        "deleted",
                    ]
                ),
                name="files_storedfile_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(scan_status__in=["pending", "clean", "infected", "failed"]),
                name="files_storedfile_scan_status_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(object_key=""),
                name="files_storedfile_object_key_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(original_filename=""),
                name="files_storedfile_filename_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="ready") | models.Q(scan_status="clean"),
                name="files_storedfile_ready_requires_clean_scan",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.id}"

    def clean(self) -> None:
        super().clean()
        self.object_key = validate_object_key(self.object_key)
        self.original_filename = self.original_filename.strip()
        self.content_type = self.content_type.strip()
        self.checksum = self.checksum.strip()
        if not self.original_filename:
            raise ValidationError({"original_filename": "Enter a file name."})
        if self.status != self.Status.PENDING and not self.checksum:
            raise ValidationError({"checksum": "Enter a file checksum."})
        if self.status == self.Status.READY and self.scan_status != self.ScanStatus.CLEAN:
            raise ValidationError({"status": "Ready files require a clean scan."})
        if self.status == self.Status.DELETED and self.deleted_at is None:
            raise ValidationError({"deleted_at": "Deleted files require a deletion time."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)


class RecordAttachment(models.Model):
    """Tenant-owned link from a ready file to a record attachment field."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="record_attachments",
    )
    record = models.ForeignKey(
        EntityRecord,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    field = models.ForeignKey(
        EntityField,
        on_delete=models.PROTECT,
        related_name="record_attachments",
    )
    file = models.ForeignKey(
        StoredFile,
        on_delete=models.PROTECT,
        related_name="record_attachments",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_record_attachments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="files_attachment_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["record", "field", "file"],
                name="files_attachment_record_field_file_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.record_id}:{self.file_id}"

    def clean(self) -> None:
        super().clean()
        if self.record_id and self.record.organization_id != self.organization_id:
            raise ValidationError({"record": "Record must belong to the same organization."})
        if self.field_id and self.field.organization_id != self.organization_id:
            raise ValidationError({"field": "Field must belong to the same organization."})
        if self.file_id and self.file.organization_id != self.organization_id:
            raise ValidationError({"file": "File must belong to the same organization."})
        if self.record_id and self.field_id and self.field.entity_id != self.record.entity_id:
            raise ValidationError({"field": "Field must belong to the record entity."})
        if self.field_id and self.field.field_type != EntityField.FieldType.ATTACHMENT:
            raise ValidationError({"field": "Attachments require an attachment field."})
        if self.record_id and self.record.deleted_at is not None:
            raise ValidationError({"record": "Deleted records cannot receive attachments."})
        if self.file_id and self.file.status != StoredFile.Status.READY:
            raise ValidationError({"file": "Only ready files can be attached."})
        attachment_field = (
            self.field_id and self.field.field_type == EntityField.FieldType.ATTACHMENT
        )
        if attachment_field and self.file_id:
            configuration = normalize_attachment_configuration(self.field.configuration)
            if self.file.content_type not in configuration["allowedTypes"]:
                raise ValidationError({"file": "This file type is not allowed for the field."})
            if self.file.size_bytes > configuration["maxFileBytes"]:
                raise ValidationError({"file": "This file exceeds the field size limit."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.full_clean()
        super().save(*args, **kwargs)
