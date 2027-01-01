from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from audit.services import append_audit_event
from files.models import RecordAttachment, StoredFile
from files.object_storage import delete_object, head_object, list_object_keys
from tenancy.models import Organization
from tenancy.testing import bind_tenant

_CLEANUP_STATUSES = (
    StoredFile.Status.PENDING,
    StoredFile.Status.UPLOADED,
    StoredFile.Status.QUARANTINED,
    StoredFile.Status.READY,
    StoredFile.Status.REJECTED,
)


@dataclass(frozen=True)
class CleanupResult:
    deleted_files: int
    deleted_objects: int
    retained_attached: int


def cleanup_organization_files(*, organization: Organization) -> CleanupResult:
    bind_tenant(organization)
    deleted_files = 0
    deleted_objects = 0
    retained_attached = 0
    now = timezone.now()
    candidates = list(
        StoredFile.objects.filter(
            organization=organization,
            status__in=_CLEANUP_STATUSES,
            retain_until__lte=now,
        )
    )
    for stored in candidates:
        attached = RecordAttachment.objects.filter(
            organization=organization,
            file=stored,
        ).exists()
        if attached:
            retained_attached += 1
            continue
        if head_object(stored.object_key) is not None:
            delete_object(stored.object_key)
            deleted_objects += 1
        _mark_deleted(stored)
        deleted_files += 1

    live_keys = set(
        StoredFile.objects.filter(organization=organization)
        .exclude(status=StoredFile.Status.DELETED)
        .values_list("object_key", flat=True)
    )
    prefix = f"org/{organization.id}/files/"
    for object_key in list_object_keys(prefix=prefix):
        if object_key in live_keys:
            continue
        delete_object(object_key)
        deleted_objects += 1
    return CleanupResult(
        deleted_files=deleted_files,
        deleted_objects=deleted_objects,
        retained_attached=retained_attached,
    )


def organization_file_quota_usage(*, organization: Organization) -> int:
    bind_tenant(organization)
    return (
        StoredFile.objects.filter(organization=organization)
        .exclude(status=StoredFile.Status.DELETED)
        .count()
    )


def _mark_deleted(stored: StoredFile) -> None:
    with transaction.atomic():
        locked = StoredFile.objects.select_for_update().get(pk=stored.pk)
        if locked.status == StoredFile.Status.DELETED:
            return
        locked.status = StoredFile.Status.DELETED
        locked.deleted_at = timezone.now()
        if not locked.checksum:
            locked.checksum = "sha256:deleted"
        locked.save(update_fields=["status", "deleted_at", "checksum", "updated_at"])
        append_audit_event(
            organization=locked.organization,
            actor=None,
            target_type="stored_file",
            target_id=locked.id,
            event="file.cleanup.delete",
            after={"status": locked.status},
        )


def cleanup_organization_id(organization_id: UUID) -> CleanupResult:
    organization = Organization.objects.get(pk=organization_id)
    return cleanup_organization_files(organization=organization)
