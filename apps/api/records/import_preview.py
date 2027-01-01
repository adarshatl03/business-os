"""Staged CSV/XLSX import preview. This path never creates or updates records."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone

from applications.models import Application
from audit.services import append_audit_event
from entities.models import Entity
from entities.system_fields import is_system_family
from identity.models import User
from policy.field_masks import writable_field_ids
from records.canonical import canonical_field_id
from records.import_format import (
    IMPORT_FORMAT_VERSION,
    MAX_IMPORT_BYTES,
    detect_import_format,
    parse_import_mapping,
    parse_import_table,
)
from records.import_policy import import_policy_document
from records.import_validate import validate_import_preview_rows
from records.models import ImportJob, ImportPreview
from records.schema_read import get_published_entity_schema
from tenancy.models import Membership, Organization

PREVIEW_TTL = timedelta(hours=24)
PREVIEW_ROW_LIMIT = 20
MAX_FILENAME_CHARS = 255


def _invalid(message: str) -> ValidationError:
    return ValidationError({"import": message})


def _safe_filename(filename: str) -> str:
    if not isinstance(filename, str):
        raise _invalid("Import filename is required.")
    base = filename.strip().replace("\\", "/").rsplit("/", 1)[-1]
    if not base or base in {".", ".."}:
        raise _invalid("Import filename is required.")
    if len(base) > MAX_FILENAME_CHARS:
        raise _invalid("Import filename is too long.")
    detect_import_format(base)
    return base


def _require_writable_application(entity: Entity) -> None:
    if entity.application.status in {
        Application.Status.UNPUBLISHED,
        Application.Status.ARCHIVED,
    }:
        raise ValidationError(
            {"non_field_errors": "This application is not accepting record writes."}
        )


def _load_entity(*, organization: Organization, entity_id: UUID) -> Entity:
    entity = (
        Entity.objects.select_related("application", "active_version")
        .filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        )
        .first()
    )
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    return entity


def importable_fields(
    *,
    membership: Membership,
    fields: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    field_ids: list[UUID] = []
    candidates: list[dict[str, Any]] = []
    for field in fields:
        if not isinstance(field, dict):
            continue
        field_type = str(field.get("fieldType") or "")
        if is_system_family(field_type) or field_type == "attachment" or field.get("readOnly"):
            continue
        try:
            field_id = UUID(canonical_field_id(field.get("id")))
        except TypeError, ValueError, ValidationError:
            continue
        field_ids.append(field_id)
        candidates.append(field)
    writable = writable_field_ids(membership=membership, field_ids=field_ids)
    return [field for field in candidates if canonical_field_id(field.get("id")) in writable]


def _field_tokens(field: dict[str, Any]) -> set[str]:
    tokens = {canonical_field_id(field.get("id")).casefold()}
    alias = str(field.get("alias") or "").strip()
    label = str(field.get("label") or "").strip()
    if alias:
        tokens.add(alias.casefold())
    if label:
        tokens.add(label.casefold())
    return tokens


def suggest_import_mapping(
    *,
    headers: list[str],
    fields: list[dict[str, Any]],
) -> list[dict[str, str]]:
    unused = list(fields)
    suggested: list[dict[str, str]] = []
    for header in headers:
        needle = header.strip().casefold()
        matches = [field for field in unused if needle in _field_tokens(field)]
        if len(matches) != 1:
            continue
        field = matches[0]
        unused.remove(field)
        suggested.append(
            {
                "header": header,
                "fieldId": canonical_field_id(field.get("id")),
            }
        )
    return suggested


def _mapping_document(columns: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "formatVersion": IMPORT_FORMAT_VERSION,
        "columns": [{"header": item["header"], "fieldId": item["fieldId"]} for item in columns],
    }


def _normalize_mapping_document(document: Any) -> Any:
    if not isinstance(document, dict):
        return document
    columns = document.get("columns")
    if not isinstance(columns, list):
        return document
    normalized = []
    for column in columns:
        if not isinstance(column, dict):
            normalized.append(column)
            continue
        field_id = column.get("fieldId")
        normalized.append(
            {
                "header": column.get("header"),
                "fieldId": str(field_id) if field_id is not None else field_id,
            }
        )
    return {
        "formatVersion": document.get("formatVersion"),
        "columns": normalized,
    }


def _parse_mapping_payload(payload: Any) -> Any:
    if payload in (None, ""):
        return None
    if isinstance(payload, dict):
        return _normalize_mapping_document(payload)
    if isinstance(payload, str):
        try:
            return _normalize_mapping_document(json.loads(payload))
        except json.JSONDecodeError as exc:
            raise _invalid("Import mapping must be an object.") from exc
    raise _invalid("Import mapping must be an object.")


def _validated_mapping(
    payload: Any,
    *,
    headers: list[str],
    fields: list[dict[str, Any]],
) -> dict[str, Any] | None:
    document = _parse_mapping_payload(payload)
    if document is None:
        return None
    parsed = parse_import_mapping(document, headers=headers, fields=fields)
    return _mapping_document(parsed)


def _read_upload(upload: UploadedFile | None) -> tuple[str, bytes]:
    if upload is None:
        raise _invalid("Import file is required.")
    filename = _safe_filename(upload.name or "")
    size = getattr(upload, "size", None)
    if isinstance(size, int) and size > MAX_IMPORT_BYTES:
        raise _invalid("Import file exceeds the size limit.")
    content = upload.read()
    if not isinstance(content, (bytes, bytearray)):
        raise _invalid("Import content must be bytes.")
    if len(content) > MAX_IMPORT_BYTES:
        raise _invalid("Import file exceeds the size limit.")
    return filename, bytes(content)


def _preview_payload(
    preview: ImportPreview,
    *,
    membership: Membership,
    fields: list[dict[str, Any]],
) -> dict[str, Any]:
    importable = importable_fields(membership=membership, fields=fields)
    mapping = None
    if isinstance(preview.mapping, dict):
        try:
            mapping = _validated_mapping(
                preview.mapping,
                headers=list(preview.headers),
                fields=importable,
            )
        except ValidationError:
            mapping = None
    suggested = suggest_import_mapping(headers=list(preview.headers), fields=importable)
    mapped_headers = {item["header"] for item in (mapping or {}).get("columns", [])}
    if mapping is None:
        mapped_headers = {item["header"] for item in suggested}
    unmapped = [header for header in preview.headers if header not in mapped_headers]
    return {
        "id": preview.id,
        "organizationId": preview.organization_id,
        "entityId": preview.entity_id,
        "schemaVersionId": preview.schema_version_id,
        "filename": preview.filename,
        "format": preview.source_format,
        "encoding": preview.encoding or None,
        "status": preview.status,
        "byteSize": preview.byte_size,
        "rowCount": preview.row_count,
        "headers": list(preview.headers),
        "previewRows": list(preview.rows[:PREVIEW_ROW_LIMIT]),
        "mapping": mapping,
        "suggestedMapping": _mapping_document(suggested) if suggested else None,
        "unmappedHeaders": unmapped,
        "importableFields": [
            {
                "id": canonical_field_id(field.get("id")),
                "alias": str(field.get("alias") or ""),
                "label": str(field.get("label") or ""),
                "fieldType": str(field.get("fieldType") or ""),
            }
            for field in importable
        ],
        "expiresAt": preview.expires_at,
        "createdAt": preview.created_at,
        "updatedAt": preview.updated_at,
        "recordsCommitted": False,
        "policy": import_policy_document(),
        "validation": (
            validate_import_preview_rows(
                organization=preview.organization,
                membership=membership,
                preview=preview,
                mapping=mapping,
                fields=fields,
            )
            if mapping is not None
            else None
        ),
    }


def create_import_preview(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    entity_id: UUID,
    upload: UploadedFile | None,
    mapping_payload: Any = None,
) -> dict[str, Any]:
    entity = _load_entity(organization=organization, entity_id=entity_id)
    _require_writable_application(entity)
    schema = get_published_entity_schema(organization=organization, entity_id=entity.id)
    fields = list(schema.get("fields") or [])
    importable = importable_fields(membership=membership, fields=fields)
    filename, content = _read_upload(upload)
    table = parse_import_table(filename, content)
    headers = list(table["headers"])
    mapping = _validated_mapping(mapping_payload, headers=headers, fields=importable)
    if mapping is None:
        suggested = suggest_import_mapping(headers=headers, fields=importable)
        if len(suggested) == len(headers):
            mapping = _validated_mapping(
                _mapping_document(suggested),
                headers=headers,
                fields=importable,
            )
    with transaction.atomic():
        preview = ImportPreview.objects.create(
            organization=organization,
            entity=entity,
            schema_version_id=UUID(str(schema["schemaVersionId"])),
            actor=actor,
            filename=filename,
            source_format=table["format"],
            encoding=table.get("encoding") or "",
            headers=headers,
            rows=table["rows"],
            mapping=mapping,
            status=ImportPreview.Status.PREVIEW,
            byte_size=len(content),
            row_count=len(table["rows"]),
            expires_at=timezone.now() + PREVIEW_TTL,
        )
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="import_preview",
            target_id=preview.id,
            event="import.preview.create",
            after={
                "filename": preview.filename,
                "format": preview.source_format,
                "rowCount": preview.row_count,
                "mapped": mapping is not None,
            },
        )
    return _preview_payload(preview, membership=membership, fields=fields)


def get_import_preview(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    preview_id: UUID,
) -> dict[str, Any]:
    preview = (
        ImportPreview.objects.select_related("entity", "entity__application", "schema_version")
        .filter(
            organization=organization,
            pk=preview_id,
            actor=actor,
            expires_at__gt=timezone.now(),
        )
        .first()
    )
    if preview is None:
        raise ValidationError({"import": "Import preview not found."})
    schema = get_published_entity_schema(
        organization=organization,
        entity_id=preview.entity_id,
        schema_version_id=preview.schema_version_id,
    )
    return _preview_payload(
        preview,
        membership=membership,
        fields=list(schema.get("fields") or []),
    )


def update_import_preview_mapping(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    preview_id: UUID,
    mapping_payload: Any,
) -> dict[str, Any]:
    with transaction.atomic():
        preview = (
            ImportPreview.objects.select_for_update()
            .select_related("entity", "entity__application")
            .filter(
                organization=organization,
                pk=preview_id,
                actor=actor,
                expires_at__gt=timezone.now(),
            )
            .first()
        )
        if preview is None:
            raise ValidationError({"import": "Import preview not found."})
        if ImportJob.objects.filter(organization=organization, preview=preview).exists():
            raise _invalid("Import mapping cannot change after commit.")
        _require_writable_application(preview.entity)
        schema = get_published_entity_schema(
            organization=organization,
            entity_id=preview.entity_id,
            schema_version_id=preview.schema_version_id,
        )
        fields = list(schema.get("fields") or [])
        importable = importable_fields(membership=membership, fields=fields)
        mapping = _validated_mapping(
            mapping_payload,
            headers=list(preview.headers),
            fields=importable,
        )
        if mapping is None:
            raise _invalid("Import mapping is required.")
        preview.mapping = mapping
        preview.save(update_fields=["mapping", "updated_at"])
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="import_preview",
            target_id=preview.id,
            event="import.preview.map",
            after={"mapped": True, "columnCount": len(mapping["columns"])},
        )
    return _preview_payload(preview, membership=membership, fields=fields)
