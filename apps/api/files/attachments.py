from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.services import append_audit_event
from entities.attachment_fields import normalize_attachment_configuration
from entities.models import EntityField
from files.models import RecordAttachment, StoredFile
from identity.models import User
from policy.field_masks import field_access_for, readable_field_ids
from policy.models import FieldPermission
from policy.resolution import GrantDecision
from records.access import queryset_for_record_scope
from records.exceptions import RecordVersionConflict
from records.models import EntityRecord
from records.services import (
    _lock_application_and_entity_for_write,
    _require_writable_application,
    get_entity_record,
)
from records.validation import load_record_definitions
from tenancy.models import Membership, Organization


def attachment_payload(link: RecordAttachment) -> dict[str, Any]:
    stored = link.file
    return {
        "id": link.id,
        "recordId": link.record_id,
        "fieldId": link.field_id,
        "fileId": link.file_id,
        "filename": stored.original_filename,
        "contentType": stored.content_type,
        "sizeBytes": stored.size_bytes,
        "createdAt": link.created_at,
    }


def list_record_attachments(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    record_id: UUID,
) -> tuple[EntityRecord, list[RecordAttachment]]:
    record = get_entity_record(
        organization=organization,
        actor=actor,
        decision=decision,
        record_id=record_id,
    )
    links = list(
        RecordAttachment.objects.select_related("file")
        .filter(organization=organization, record=record)
        .order_by("created_at", "id")
    )
    readable = readable_field_ids(
        membership=membership,
        field_ids={link.field_id for link in links},
    )
    return record, [link for link in links if str(link.field_id) in readable]


def link_record_attachment(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    record_id: UUID,
    field_id: UUID,
    file_id: UUID,
    expected_record_version: int,
) -> tuple[RecordAttachment, EntityRecord]:
    with transaction.atomic():
        record = _lock_writable_record(
            organization=organization,
            actor=actor,
            decision=decision,
            record_id=record_id,
            expected_record_version=expected_record_version,
        )
        field = _writable_attachment_field(
            organization=organization,
            membership=membership,
            record=record,
            field_id=field_id,
        )
        stored = _ready_actor_file(
            organization=organization,
            actor=actor,
            file_id=file_id,
        )
        configuration = _field_configuration(record=record, field=field)
        if stored.content_type not in configuration["allowedTypes"]:
            raise ValidationError({"fileId": "This file type is not allowed for the field."})
        if stored.size_bytes > configuration["maxFileBytes"]:
            raise ValidationError({"fileId": "This file exceeds the field size limit."})
        current_count = RecordAttachment.objects.filter(
            organization=organization,
            record=record,
            field=field,
        ).count()
        if current_count >= configuration["maxFiles"]:
            raise ValidationError(
                {"fieldId": "This field already has the maximum number of files."}
            )
        if RecordAttachment.objects.filter(
            organization=organization,
            record=record,
            field=field,
            file=stored,
        ).exists():
            raise ValidationError({"fileId": "This file is already attached."})
        try:
            link = RecordAttachment.objects.create(
                organization=organization,
                record=record,
                field=field,
                file=stored,
                created_by=actor,
            )
        except IntegrityError as exc:
            raise ValidationError({"fileId": "This file is already attached."}) from exc
        record.record_version = record.record_version + 1
        record.updated_by = actor
        record.save(update_fields=["record_version", "updated_by", "updated_at"])
        stored.retain_until = None
        stored.save(update_fields=["retain_until", "updated_at"])
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="record_attachment",
            target_id=link.id,
            event="record.attachment.link",
            after={
                "recordId": str(record.id),
                "fieldId": str(field.id),
                "fileId": str(stored.id),
                "recordVersion": record.record_version,
            },
        )
        return link, record


def unlink_record_attachment(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    record_id: UUID,
    attachment_id: UUID,
    expected_record_version: int,
) -> EntityRecord:
    with transaction.atomic():
        record = _lock_writable_record(
            organization=organization,
            actor=actor,
            decision=decision,
            record_id=record_id,
            expected_record_version=expected_record_version,
        )
        link = (
            RecordAttachment.objects.select_related("file", "field")
            .filter(
                organization=organization,
                record=record,
                pk=attachment_id,
            )
            .first()
        )
        if link is None:
            raise ValidationError({"attachment": "Attachment not found."})
        _writable_attachment_field(
            organization=organization,
            membership=membership,
            record=record,
            field_id=link.field_id,
        )
        before = {
            "recordId": str(record.id),
            "fieldId": str(link.field_id),
            "fileId": str(link.file_id),
            "recordVersion": record.record_version,
        }
        stored = link.file
        link.delete()
        remaining = RecordAttachment.objects.filter(
            organization=organization,
            file=stored,
        ).exists()
        if not remaining:
            stored.retain_until = timezone.now() + timedelta(
                seconds=int(settings.UNATTACHED_FILE_RETENTION_SECONDS)
            )
            stored.save(update_fields=["retain_until", "updated_at"])
        record.record_version = record.record_version + 1
        record.updated_by = actor
        record.save(update_fields=["record_version", "updated_by", "updated_at"])
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="record_attachment",
            target_id=attachment_id,
            event="record.attachment.unlink",
            before=before,
            after={"recordVersion": record.record_version},
        )
        return record


def _lock_writable_record(
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
    record_id: UUID,
    expected_record_version: int,
) -> EntityRecord:
    located = (
        queryset_for_record_scope(
            EntityRecord.objects.filter(
                organization=organization,
                deleted_at__isnull=True,
            ),
            organization=organization,
            actor=actor,
            decision=decision,
        )
        .filter(pk=record_id)
        .first()
    )
    if located is None:
        raise ValidationError({"record": "Record not found."})
    _lock_application_and_entity_for_write(
        organization=organization,
        entity_id=located.entity_id,
    )
    record = (
        queryset_for_record_scope(
            EntityRecord.objects.select_for_update().filter(
                organization=organization,
                deleted_at__isnull=True,
            ),
            organization=organization,
            actor=actor,
            decision=decision,
        )
        .filter(pk=record_id)
        .first()
    )
    if record is None:
        raise ValidationError({"record": "Record not found."})
    if record.record_version != expected_record_version:
        raise RecordVersionConflict()
    _require_writable_application(record.entity)
    return record


def _writable_attachment_field(
    *,
    organization: Organization,
    membership: Membership,
    record: EntityRecord,
    field_id: UUID,
) -> EntityField:
    definitions = load_record_definitions(
        organization=organization,
        entity=record.entity,
        schema_version=record.schema_version,
    )
    definition = definitions.get(str(field_id))
    field = EntityField.objects.filter(
        organization=organization,
        entity_id=record.entity_id,
        pk=field_id,
    ).first()
    if definition is None or field is None:
        raise ValidationError({"fieldId": "Field not found."})
    if definition.get("type") != EntityField.FieldType.ATTACHMENT:
        raise ValidationError({"fieldId": "Attachments require an attachment field."})
    access = field_access_for(membership=membership, field_id=field.id)
    if access != FieldPermission.Access.WRITE:
        if access == FieldPermission.Access.READ:
            raise ValidationError({str(field.id): "This field cannot be written."})
        raise ValidationError({"non_field_errors": ["One or more fields cannot be written."]})
    return field


def _ready_actor_file(
    *,
    organization: Organization,
    actor: User,
    file_id: UUID,
) -> StoredFile:
    stored = StoredFile.objects.filter(
        organization=organization,
        pk=file_id,
        uploaded_by=actor,
    ).first()
    if stored is None or stored.status == StoredFile.Status.DELETED:
        raise ValidationError({"file": "File not found."})
    ready = (
        stored.status == StoredFile.Status.READY
        and stored.scan_status == StoredFile.ScanStatus.CLEAN
    )
    if not ready:
        raise ValidationError({"fileId": "Only ready files can be attached."})
    return stored


def _field_configuration(*, record: EntityRecord, field: EntityField) -> dict[str, Any]:
    definitions = load_record_definitions(
        organization=record.organization,
        entity=record.entity,
        schema_version=record.schema_version,
    )
    definition = definitions.get(str(field.id), {})
    configuration = definition.get("configuration")
    if not isinstance(configuration, dict):
        configuration = field.configuration
    return normalize_attachment_configuration(configuration)
