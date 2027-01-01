from __future__ import annotations

import hashlib
from datetime import timedelta
from uuid import UUID, uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from audit.services import append_audit_event
from files.content import verify_declared_content
from files.exceptions import QuotaExceeded
from files.models import StoredFile
from files.object_storage import (
    head_object,
    read_object_bytes,
    require_object_storage_settings,
    s3_client,
)
from files.scanner import ScanResult, scan_bytes
from files.validation import validate_upload_declaration
from identity.models import User
from tenancy.models import Organization


def initiate_upload(
    *,
    organization: Organization,
    actor: User,
    filename: str,
    content_type: str,
    size_bytes: int,
    classification: str = StoredFile.Classification.STANDARD,
) -> tuple[StoredFile, str, dict[str, str]]:
    safe_name, declared_type = validate_upload_declaration(
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        max_upload_bytes=int(settings.MAX_UPLOAD_BYTES),
    )
    if classification not in StoredFile.Classification.values:
        raise ValidationError({"classification": "Enter a supported classification."})

    with transaction.atomic():
        active_count = (
            StoredFile.objects.filter(organization=organization)
            .exclude(status=StoredFile.Status.DELETED)
            .count()
        )
        if active_count >= int(settings.MAX_FILES_PER_ORGANIZATION):
            raise QuotaExceeded()
        pending_count = StoredFile.objects.filter(
            organization=organization,
            uploaded_by=actor,
            status=StoredFile.Status.PENDING,
        ).count()
        if pending_count >= int(settings.MAX_PENDING_UPLOADS_PER_ACTOR):
            raise QuotaExceeded()

        file_id = uuid4()
        stored = StoredFile.objects.create(
            id=file_id,
            organization=organization,
            uploaded_by=actor,
            object_key=f"org/{organization.id}/files/{file_id}",
            original_filename=safe_name,
            content_type=declared_type,
            classification=classification,
            size_bytes=size_bytes,
            status=StoredFile.Status.PENDING,
            scan_status=StoredFile.ScanStatus.PENDING,
            retain_until=timezone.now()
            + timedelta(seconds=int(settings.PENDING_UPLOAD_TTL_SECONDS)),
        )
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="stored_file",
            target_id=stored.id,
            event="file.upload.initiate",
            after={
                "filename": stored.original_filename,
                "contentType": stored.content_type,
                "sizeBytes": stored.size_bytes,
                "status": stored.status,
            },
        )

    config = require_object_storage_settings()
    upload_url = s3_client().generate_presigned_url(
        "put_object",
        Params={
            "Bucket": config["bucket"],
            "Key": stored.object_key,
            "ContentType": stored.content_type,
        },
        ExpiresIn=int(settings.UPLOAD_URL_TTL_SECONDS),
        HttpMethod="PUT",
    )
    headers = {"Content-Type": stored.content_type}
    return stored, upload_url, headers


def upload_expires_at():
    return timezone.now() + timedelta(seconds=int(settings.UPLOAD_URL_TTL_SECONDS))


def _reject_file(stored: StoredFile, *, checksum: str, reason: str) -> None:
    stored.status = StoredFile.Status.REJECTED
    stored.checksum = checksum
    stored.retain_until = timezone.now() + timedelta(
        seconds=int(settings.REJECTED_FILE_RETENTION_SECONDS)
    )
    stored.save(update_fields=["status", "checksum", "retain_until", "updated_at"])
    append_audit_event(
        organization=stored.organization,
        actor=stored.uploaded_by,
        target_type="stored_file",
        target_id=stored.id,
        event="file.upload.reject",
        after={"status": stored.status, "reason": reason},
        reason=reason,
    )


def finalize_upload(
    *,
    organization: Organization,
    actor: User,
    file_id: UUID,
) -> StoredFile:
    max_bytes = int(settings.MAX_UPLOAD_BYTES)
    with transaction.atomic():
        stored = (
            StoredFile.objects.select_for_update()
            .filter(organization=organization, pk=file_id)
            .first()
        )
        if stored is None or stored.uploaded_by_id != actor.id:
            raise StoredFile.DoesNotExist
        if (
            stored.status
            in {
                StoredFile.Status.UPLOADED,
                StoredFile.Status.QUARANTINED,
                StoredFile.Status.READY,
                StoredFile.Status.REJECTED,
            }
            and stored.checksum
        ):
            if stored.status in {StoredFile.Status.UPLOADED, StoredFile.Status.QUARANTINED}:
                stored = quarantine_and_scan(stored, actor=actor)
            return stored
        if stored.status != StoredFile.Status.PENDING:
            raise ValidationError({"status": "This upload can no longer be finalized."})
        object_key = stored.object_key
        declared_size = stored.size_bytes
        content_type = stored.content_type

    metadata = head_object(object_key)
    if metadata is None:
        raise ValidationError({"fileId": "The uploaded object was not found."})

    actual_size = int(metadata.get("ContentLength") or 0)
    payload = read_object_bytes(object_key, max_bytes=max_bytes)
    checksum = hashlib.sha256(payload).hexdigest()

    with transaction.atomic():
        stored = StoredFile.objects.select_for_update().get(
            organization=organization,
            pk=file_id,
        )
        if (
            stored.status
            in {
                StoredFile.Status.UPLOADED,
                StoredFile.Status.QUARANTINED,
                StoredFile.Status.READY,
                StoredFile.Status.REJECTED,
            }
            and stored.checksum
        ):
            if stored.status in {StoredFile.Status.UPLOADED, StoredFile.Status.QUARANTINED}:
                stored = quarantine_and_scan(stored, actor=actor)
            return stored
        if stored.status != StoredFile.Status.PENDING:
            raise ValidationError({"status": "This upload can no longer be finalized."})
        reject_reason = ""
        reject_error: ValidationError | None = None
        if actual_size != declared_size or actual_size != len(payload) or actual_size > max_bytes:
            reject_reason = "size_mismatch"
            reject_error = ValidationError(
                {"sizeBytes": "The uploaded object size does not match."}
            )
        else:
            try:
                verify_declared_content(content_type=content_type, payload=payload)
            except ValidationError as exc:
                reject_reason = "content_mismatch"
                reject_error = exc
        if reject_error is not None:
            _reject_file(stored, checksum=checksum, reason=reject_reason)
        else:
            stored.size_bytes = actual_size
            stored.checksum = checksum
            stored.status = StoredFile.Status.UPLOADED
            stored.save(update_fields=["size_bytes", "checksum", "status", "updated_at"])
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="stored_file",
                target_id=stored.id,
                event="file.upload.finalize",
                after={
                    "status": stored.status,
                    "sizeBytes": stored.size_bytes,
                    "checksum": stored.checksum,
                },
            )
    if reject_error is not None:
        raise reject_error
    stored = quarantine_and_scan(stored, actor=actor)
    return stored


def quarantine_and_scan(stored: StoredFile, *, actor: User) -> StoredFile:
    max_bytes = int(settings.MAX_UPLOAD_BYTES)
    with transaction.atomic():
        locked = StoredFile.objects.select_for_update().get(pk=stored.pk)
        ready = (
            locked.status == StoredFile.Status.READY
            and locked.scan_status == StoredFile.ScanStatus.CLEAN
        )
        if ready:
            return locked
        if locked.status == StoredFile.Status.REJECTED:
            return locked
        locked.status = StoredFile.Status.QUARANTINED
        locked.scan_status = StoredFile.ScanStatus.PENDING
        locked.save(update_fields=["status", "scan_status", "updated_at"])
        object_key = locked.object_key
        stored = locked

    try:
        payload = read_object_bytes(object_key, max_bytes=max_bytes)
        result = scan_bytes(payload)
    except Exception:
        result = ScanResult(ScanResult.FAILED, "scan_error")

    with transaction.atomic():
        locked = StoredFile.objects.select_for_update().get(pk=stored.pk)
        if result.status == ScanResult.CLEAN:
            locked.scan_status = StoredFile.ScanStatus.CLEAN
            locked.status = StoredFile.Status.READY
            event = "file.scan.clean"
        elif result.status == ScanResult.INFECTED:
            locked.scan_status = StoredFile.ScanStatus.INFECTED
            locked.status = StoredFile.Status.REJECTED
            event = "file.scan.infected"
        else:
            locked.scan_status = StoredFile.ScanStatus.FAILED
            locked.status = StoredFile.Status.QUARANTINED
            event = "file.scan.failed"
        if locked.status == StoredFile.Status.READY:
            locked.retain_until = timezone.now() + timedelta(
                seconds=int(settings.UNATTACHED_FILE_RETENTION_SECONDS)
            )
        elif locked.status == StoredFile.Status.REJECTED:
            locked.retain_until = timezone.now() + timedelta(
                seconds=int(settings.REJECTED_FILE_RETENTION_SECONDS)
            )
        locked.save(update_fields=["status", "scan_status", "retain_until", "updated_at"])
        append_audit_event(
            organization=locked.organization,
            actor=actor,
            target_type="stored_file",
            target_id=locked.id,
            event=event,
            after={"status": locked.status, "scanStatus": locked.scan_status},
            reason=result.detail,
        )
        return locked
