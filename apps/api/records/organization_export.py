"""Tenant data sections for owner organization export, masked to current grants."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.conf import settings

from entities.models import Entity, EntityVersion
from files.models import RecordAttachment, StoredFile
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import field_access_for, mask_record_data, readable_field_ids
from policy.models import FieldPermission
from policy.resolution import AuthorizationTarget
from records.access import queryset_for_record_scope
from records.export_records import export_max_rows
from records.models import EntityRecord
from records.query_services import _query_fields, _readable_mask_field_ids
from tenancy.models import Membership, Organization

EXPORT_SCOPE = {
    "records": (
        "Included only for entities where the actor currently has record.read and "
        "record.export. Rows follow those record scopes."
    ),
    "fields": "Unreadable fields are omitted from record payloads.",
    "files": (
        "Metadata only. Object keys, download URLs and bytes are omitted. Sensitive "
        "file checksums are omitted."
    ),
    "versions": (
        "Published entity schema versions are included only when the actor can read "
        "schema through record.read or application.configure."
    ),
}


def build_organization_data_export(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    versions: list[dict[str, Any]] = []
    truncated = False
    remaining = export_max_rows()
    for entity in Entity.objects.filter(
        organization=organization,
        status=Entity.Status.ACTIVE,
    ).order_by("alias", "id"):
        if _can_read_schema(membership=membership, organization=organization, entity_id=entity.id):
            versions.extend(_schema_versions(organization=organization, entity=entity))
        exported, entity_truncated = _entity_records(
            organization=organization,
            actor=actor,
            membership=membership,
            entity=entity,
            remaining=remaining,
        )
        records.extend(exported)
        remaining -= len(exported)
        truncated = truncated or entity_truncated
    files, attachments = _files_and_attachments(
        organization=organization,
        actor=actor,
        membership=membership,
    )
    return {
        "scope": EXPORT_SCOPE,
        "records": records,
        "schemaVersions": versions,
        "files": files,
        "attachments": attachments,
        "truncated": truncated,
    }


def _can_read_schema(
    *,
    membership: Membership,
    organization: Organization,
    entity_id: UUID,
) -> bool:
    target = AuthorizationTarget(organization_id=organization.id, entity_id=entity_id)
    return (
        authorize(membership=membership, action="record.read", target=target).allowed
        or authorize(
            membership=membership,
            action="application.configure",
            target=AuthorizationTarget(organization_id=organization.id),
        ).allowed
    )


def _schema_versions(*, organization: Organization, entity: Entity) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for version in EntityVersion.objects.filter(organization=organization, entity=entity).order_by(
        "sequence",
        "id",
    ):
        items.append(
            {
                "id": str(version.id),
                "entityId": str(entity.id),
                "sequence": version.sequence,
                "checksum": version.checksum,
                "publishedAt": version.published_at.isoformat(),
                "schema": version.schema,
            }
        )
    return items


def _entity_records(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    entity: Entity,
    remaining: int,
) -> tuple[list[dict[str, Any]], bool]:
    scoped = _exportable_records(
        organization=organization,
        actor=actor,
        membership=membership,
        entity=entity,
    )
    if scoped is None:
        return [], False
    if remaining <= 0:
        return [], scoped.exists()
    fields = _query_fields(organization=organization, entity=entity)
    rows = list(scoped.order_by("id")[: remaining + 1])
    truncated = len(rows) > remaining
    rows = rows[:remaining]
    readable = readable_field_ids(
        membership=membership,
        field_ids=_readable_mask_field_ids(fields=fields, records=rows),
    )
    items = []
    for record in rows:
        items.append(
            {
                "id": str(record.id),
                "entityId": str(entity.id),
                "schemaVersionId": str(record.schema_version_id),
                "recordVersion": record.record_version,
                "data": mask_record_data(
                    membership=membership,
                    data=record.data,
                    readable=readable,
                ),
            }
        )
    return items, truncated


def _files_and_attachments(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    visible_file_ids: set[UUID] = set()
    attachments: list[dict[str, Any]] = []
    links = RecordAttachment.objects.filter(organization=organization).select_related(
        "record",
        "field",
        "file",
    )
    for link in links:
        if link.record.deleted_at is not None:
            continue
        target = AuthorizationTarget(
            organization_id=organization.id,
            entity_id=link.record.entity_id,
            record_id=link.record_id,
        )
        read = authorize(membership=membership, action="record.read", target=target)
        export = authorize(membership=membership, action="record.export", target=target)
        if not read.allowed or not export.allowed:
            continue
        scoped = EntityRecord.objects.filter(organization=organization, pk=link.record_id)
        scoped = queryset_for_record_scope(
            scoped,
            organization=organization,
            actor=actor,
            decision=read,
        )
        scoped = queryset_for_record_scope(
            scoped,
            organization=organization,
            actor=actor,
            decision=export,
        )
        if not scoped.exists():
            continue
        if field_access_for(membership=membership, field_id=link.field_id) not in {
            FieldPermission.Access.READ,
            FieldPermission.Access.WRITE,
        }:
            continue
        visible_file_ids.add(link.file_id)
        attachments.append(
            {
                "id": str(link.id),
                "recordId": str(link.record_id),
                "fieldId": str(link.field_id),
                "fileId": str(link.file_id),
            }
        )
    uploaded = StoredFile.objects.filter(
        organization=organization,
        uploaded_by=actor,
    ).exclude(status=StoredFile.Status.DELETED)
    for stored in uploaded:
        visible_file_ids.add(stored.id)
    files: list[dict[str, Any]] = []
    max_files = int(getattr(settings, "MAX_FILES_PER_ORGANIZATION", 1000))
    queryset = (
        StoredFile.objects.filter(
            organization=organization,
            pk__in=visible_file_ids,
        )
        .exclude(status=StoredFile.Status.DELETED)
        .order_by("id")[:max_files]
    )
    for stored in queryset:
        item = {
            "id": str(stored.id),
            "filename": stored.original_filename,
            "contentType": stored.content_type,
            "sizeBytes": stored.size_bytes,
            "status": stored.status,
            "scanStatus": stored.scan_status,
            "classification": stored.classification,
        }
        if stored.classification != StoredFile.Classification.SENSITIVE:
            item["checksum"] = stored.checksum
        files.append(item)
    return files, attachments


def _exportable_records(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    entity: Entity,
):
    target = AuthorizationTarget(organization_id=organization.id, entity_id=entity.id)
    read = authorize(membership=membership, action="record.read", target=target)
    export = authorize(membership=membership, action="record.export", target=target)
    if not read.allowed or not export.allowed:
        return None
    scoped = EntityRecord.objects.filter(
        organization=organization,
        entity=entity,
        deleted_at__isnull=True,
    )
    scoped = queryset_for_record_scope(
        scoped,
        organization=organization,
        actor=actor,
        decision=read,
    )
    return queryset_for_record_scope(
        scoped,
        organization=organization,
        actor=actor,
        decision=export,
    )
