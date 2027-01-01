from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from audit.services import append_audit_event
from files.disposition import content_disposition_attachment, safe_download_content_type
from files.models import RecordAttachment, StoredFile
from files.object_storage import require_object_storage_settings, s3_client
from identity.models import User
from policy.field_masks import field_access_for
from policy.models import FieldPermission
from policy.resolution import GrantDecision
from records.access import queryset_for_record_scope
from records.models import EntityRecord
from tenancy.models import Membership, Organization

_READABLE_FIELD_ACCESS = {FieldPermission.Access.READ, FieldPermission.Access.WRITE}


def download_ttl_seconds() -> int:
    ttl = int(settings.DOWNLOAD_URL_TTL_SECONDS)
    if ttl < 1:
        return 1
    return ttl


def download_expires_at():
    return timezone.now() + timedelta(seconds=download_ttl_seconds())


def file_metadata_payload(stored: StoredFile) -> dict[str, Any]:
    return {
        "fileId": stored.id,
        "filename": stored.original_filename,
        "contentType": stored.content_type,
        "sizeBytes": stored.size_bytes,
        "status": stored.status,
        "scanStatus": stored.scan_status,
        "checksum": stored.checksum,
        "classification": stored.classification,
    }


def get_visible_file(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    file_id: UUID,
) -> StoredFile:
    stored = StoredFile.objects.filter(organization=organization, pk=file_id).first()
    if stored is None or stored.status == StoredFile.Status.DELETED:
        raise ValidationError({"file": "File not found."})
    if stored.uploaded_by_id == actor.id:
        return stored
    if _attached_file_is_readable(
        organization=organization,
        actor=actor,
        membership=membership,
        decision=decision,
        stored=stored,
    ):
        return stored
    raise ValidationError({"file": "File not found."})


def authorize_download(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    file_id: UUID,
) -> tuple[StoredFile, str]:
    stored = get_visible_file(
        organization=organization,
        actor=actor,
        membership=membership,
        decision=decision,
        file_id=file_id,
    )
    ready = (
        stored.status == StoredFile.Status.READY
        and stored.scan_status == StoredFile.ScanStatus.CLEAN
    )
    if not ready:
        raise ValidationError({"fileId": "Only ready files can be downloaded."})
    download_url = _signed_download_url(stored)
    append_audit_event(
        organization=organization,
        actor=actor,
        target_type="stored_file",
        target_id=stored.id,
        event="file.download.authorize",
        after={
            "status": stored.status,
            "expiresInSeconds": download_ttl_seconds(),
        },
    )
    return stored, download_url


def _attached_file_is_readable(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    stored: StoredFile,
) -> bool:
    links = RecordAttachment.objects.filter(organization=organization, file=stored)
    readable_records = queryset_for_record_scope(
        EntityRecord.objects.filter(
            organization=organization,
            deleted_at__isnull=True,
            pk__in=links.values_list("record_id", flat=True),
        ),
        organization=organization,
        actor=actor,
        decision=decision,
    )
    readable_ids = set(readable_records.values_list("id", flat=True))
    for link in links:
        if link.record_id not in readable_ids:
            continue
        access = field_access_for(membership=membership, field_id=link.field_id)
        if access in _READABLE_FIELD_ACCESS:
            return True
    return False


def download_origin() -> str:
    return require_object_storage_settings()["endpoint"].rstrip("/")


def _signed_download_url(stored: StoredFile) -> str:
    config = require_object_storage_settings()
    return s3_client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": config["bucket"],
            "Key": stored.object_key,
            "ResponseContentType": safe_download_content_type(stored.content_type),
            "ResponseContentDisposition": content_disposition_attachment(
                stored.original_filename,
                fallback=f"file-{stored.id}",
            ),
        },
        ExpiresIn=download_ttl_seconds(),
        HttpMethod="GET",
    )
