"""Authorized CSV export of selected, filtered or all permitted records."""

from __future__ import annotations

import csv
import io
import json
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from audit.services import append_audit_event
from entities.models import Entity, EntityField
from entities.numeric_fields import is_numeric_family
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import mask_record_data, readable_field_ids
from policy.resolution import AuthorizationTarget, GrantDecision
from records.access import queryset_for_record_scope
from records.models import EntityRecord, ExportArtifact
from records.query_compile import compile_record_query
from records.query_limits import query_statement_timeout, throttle_query
from records.query_services import (
    _apply_text_search,
    _query_fields,
    _readable_mask_field_ids,
    _reject_unreadable_query_fields,
)
from records.spreadsheet import neutralize_spreadsheet_cell
from tenancy.models import Membership, Organization
from tenancy.testing import bind_tenant

EXPORT_FILENAME = "records.csv"
EXPORT_MODES = frozenset({"selected", "filtered", "all"})
EXPORT_REQUEST_KEYS = frozenset({"mode", "recordIds", "query"})
EXPORT_QUERY_KEYS = frozenset({"filter", "search", "sort", "select", "relationshipDepth"})


def export_max_rows() -> int:
    value = int(getattr(settings, "EXPORT_MAX_ROWS", 1000))
    return value if value > 0 else 1


def export_entity_records(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    export_decision: GrantDecision,
    read_decision: GrantDecision,
    entity_id: UUID,
    request: Any,
) -> tuple[str, bytes]:
    throttle_query(organization_id=organization.id, actor_id=actor.id)
    with query_statement_timeout():
        entity = Entity.objects.filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        ).first()
        if entity is None:
            raise ValidationError({"entity": "Entity not found."})
        payload = _validated_export_request(request)
        fields = _query_fields(organization=organization, entity=entity)
        query = payload["query"]
        _reject_unreadable_query_fields(query, membership=membership, fields=fields)
        scoped = EntityRecord.objects.filter(
            organization=organization,
            entity=entity,
            deleted_at__isnull=True,
        )
        scoped = queryset_for_record_scope(
            scoped,
            organization=organization,
            actor=actor,
            decision=read_decision,
        )
        scoped = queryset_for_record_scope(
            scoped,
            organization=organization,
            actor=actor,
            decision=export_decision,
        )
        if payload["mode"] == "selected":
            records = _selected_records(scoped, record_ids=payload["recordIds"])
            canonical_select = query.get("select")
        else:
            compiled, canonical = compile_record_query(scoped, query, fields=fields)
            compiled = _apply_text_search(
                compiled,
                search=canonical["search"],
                membership=membership,
                fields=fields,
            )
            records = _capped_records(compiled)
            canonical_select = canonical["select"]
        column_ids = _export_column_ids(
            organization=organization,
            entity=entity,
            membership=membership,
            fields=fields,
            records=records,
            selected=canonical_select,
        )
        content = _csv_bytes(
            records=records,
            membership=membership,
            column_ids=column_ids,
            field_types={field["id"]: field["type"] for field in fields},
        )
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity",
            target_id=entity.id,
            event="record.export",
            after={
                "mode": payload["mode"],
                "rowCount": len(records),
                "columnCount": len(column_ids),
            },
        )
        return EXPORT_FILENAME, content, len(records)


def export_artifact_ttl():
    seconds = int(getattr(settings, "EXPORT_ARTIFACT_TTL_SECONDS", 3600))
    return timedelta(seconds=seconds if seconds > 0 else 1)


def create_export_artifact(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    export_decision: GrantDecision,
    read_decision: GrantDecision,
    entity_id: UUID,
    request: Any,
) -> dict[str, Any]:
    _filename, _content, row_count = export_entity_records(
        organization=organization,
        actor=actor,
        membership=membership,
        export_decision=export_decision,
        read_decision=read_decision,
        entity_id=entity_id,
        request=request,
    )
    snapshot = dict(request) if isinstance(request, dict) else {}
    artifact = ExportArtifact.objects.create(
        organization=organization,
        entity_id=entity_id,
        actor=actor,
        request=snapshot,
        status=ExportArtifact.Status.SUCCEEDED,
        row_count=row_count,
        expires_at=timezone.now() + export_artifact_ttl(),
    )
    return _artifact_payload(artifact)


def get_export_artifact(
    *,
    organization: Organization,
    actor: User,
    artifact_id: UUID,
) -> dict[str, Any]:
    artifact = _load_owned_artifact(
        organization=organization,
        actor=actor,
        artifact_id=artifact_id,
    )
    return _artifact_payload(artifact)


def download_export_artifact(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    export_decision: GrantDecision,
    read_decision: GrantDecision,
    artifact_id: UUID,
) -> tuple[str, bytes]:
    artifact = _load_owned_artifact(
        organization=organization,
        actor=actor,
        artifact_id=artifact_id,
    )
    if artifact.entity_id is None:
        raise ValidationError({"export": "Export artifact not found."})
    filename, content, _row_count = export_entity_records(
        organization=organization,
        actor=actor,
        membership=membership,
        export_decision=export_decision,
        read_decision=read_decision,
        entity_id=artifact.entity_id,
        request=artifact.request,
    )
    append_audit_event(
        organization=organization,
        actor=actor,
        target_type="export_artifact",
        target_id=artifact.id,
        event="record.export.download",
        after={"rowCount": artifact.row_count},
    )
    return filename, content


def cleanup_expired_export_artifacts(*, organization: Organization) -> int:
    bind_tenant(organization)
    deleted, _details = ExportArtifact.objects.filter(
        organization=organization,
        expires_at__lte=timezone.now(),
    ).delete()
    return deleted


def _load_owned_artifact(
    *,
    organization: Organization,
    actor: User,
    artifact_id: UUID,
) -> ExportArtifact:
    artifact = ExportArtifact.objects.filter(
        organization=organization,
        pk=artifact_id,
        actor=actor,
    ).first()
    if artifact is None:
        raise ValidationError({"export": "Export artifact not found."})
    if artifact.expires_at <= timezone.now() or artifact.status == ExportArtifact.Status.EXPIRED:
        raise ValidationError({"export": "Export artifact not found."})
    return artifact


def _artifact_payload(artifact: ExportArtifact) -> dict[str, Any]:
    return {
        "id": artifact.id,
        "entityId": artifact.entity_id,
        "status": artifact.status,
        "rowCount": artifact.row_count,
        "expiresAt": artifact.expires_at,
        "createdAt": artifact.created_at,
    }


def actor_can_export_records(
    *,
    membership: Membership,
    organization: Organization,
    entity_id: UUID,
) -> bool:
    target = AuthorizationTarget(
        organization_id=organization.id,
        entity_id=entity_id,
    )
    read = authorize(membership=membership, action="record.read", target=target)
    export = authorize(membership=membership, action="record.export", target=target)
    return read.allowed and export.allowed


def require_record_export_read(
    *,
    membership: Membership,
    organization: Organization,
    entity_id: UUID,
) -> GrantDecision:
    decision = authorize(
        membership=membership,
        action="record.read",
        target=AuthorizationTarget(
            organization_id=organization.id,
            entity_id=entity_id,
        ),
    )
    if not decision.allowed:
        raise PermissionDenied("You cannot manage this organization.")
    return decision


def export_csv_headers(filename: str) -> dict[str, str]:
    return {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "X-Content-Type-Options": "nosniff",
    }


def _validated_export_request(request: Any) -> dict[str, Any]:
    if request in (None, ""):
        request = {}
    if not isinstance(request, dict):
        raise ValidationError({"export": "Export requests must be objects."})
    unknown = sorted(set(request) - EXPORT_REQUEST_KEYS)
    if unknown:
        raise ValidationError({unknown[0]: "Unknown request keys are not allowed."})
    mode = request.get("mode", "all")
    if mode not in EXPORT_MODES:
        raise ValidationError({"mode": "Export mode must be selected, filtered or all."})
    query = request.get("query", {})
    if query in (None, ""):
        query = {}
    if not isinstance(query, dict):
        raise ValidationError({"query": "Query requests must be objects."})
    extra_query = sorted(set(query) - EXPORT_QUERY_KEYS)
    if extra_query:
        raise ValidationError({"query": "Query requests reject unknown keys."})
    record_ids: list[UUID] = []
    if mode == "selected":
        record_ids = _validated_record_ids(request.get("recordIds"))
    elif "recordIds" in request and request.get("recordIds") not in (None, []):
        raise ValidationError({"recordIds": "recordIds are only used with selected mode."})
    return {"mode": mode, "recordIds": record_ids, "query": query}


def _validated_record_ids(value: Any) -> list[UUID]:
    if not isinstance(value, list) or not value:
        raise ValidationError({"recordIds": "Selected export requires record IDs."})
    max_rows = export_max_rows()
    if len(value) > max_rows:
        raise ValidationError(
            {"export": f"Export is limited to {max_rows} records. Narrow the selection."}
        )
    record_ids: list[UUID] = []
    seen: set[UUID] = set()
    for item in value:
        try:
            record_id = UUID(str(item))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"recordIds": "Record IDs must be UUIDs."}) from exc
        if record_id in seen:
            raise ValidationError({"recordIds": "Record IDs must be unique."})
        seen.add(record_id)
        record_ids.append(record_id)
    return record_ids


def _selected_records(queryset, *, record_ids: list[UUID]) -> list[EntityRecord]:
    found = {record.id: record for record in queryset.filter(pk__in=record_ids).order_by("id")}
    if len(found) != len(record_ids):
        raise ValidationError({"record": "Record not found."})
    return [found[record_id] for record_id in record_ids]


def _capped_records(queryset) -> list[EntityRecord]:
    max_rows = export_max_rows()
    records = list(queryset[: max_rows + 1])
    if len(records) > max_rows:
        raise ValidationError(
            {"export": f"Export is limited to {max_rows} records. Narrow the filter."}
        )
    return records


def _export_column_ids(
    *,
    organization: Organization,
    entity: Entity,
    membership: Membership,
    fields: list[dict[str, Any]],
    records: list[EntityRecord],
    selected: list[str] | None,
) -> list[str]:
    readable = readable_field_ids(
        membership=membership,
        field_ids=_readable_mask_field_ids(fields=fields, records=records),
    )
    if selected is not None:
        return [field_id for field_id in selected if field_id in readable]
    ordered: list[str] = []
    fields_qs = EntityField.objects.filter(
        organization=organization,
        entity=entity,
    ).exclude(status=EntityField.Status.ARCHIVED)
    for field in fields_qs.order_by("sort_order", "id"):
        field_id = str(field.id)
        if field_id in readable:
            ordered.append(field_id)
    return ordered


def _csv_bytes(
    *,
    records: list[EntityRecord],
    membership: Membership,
    column_ids: list[str],
    field_types: dict[str, str],
) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["recordId", *column_ids])
    for record in records:
        data = mask_record_data(
            membership=membership,
            data=record.data,
            readable=set(column_ids),
        )
        row = [neutralize_spreadsheet_cell(str(record.id))]
        for field_id in column_ids:
            row.append(
                neutralize_spreadsheet_cell(
                    _cell_text(data.get(field_id)),
                    preserve_numeric=is_numeric_family(field_types.get(field_id, "")),
                )
            )
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return str(value)
