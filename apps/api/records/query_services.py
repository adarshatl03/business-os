from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.db.models.fields.json import KeyTextTransform

from entities.models import Entity, EntityField, EntityFieldOption
from entities.text_fields import is_text_family
from identity.models import User
from policy.field_masks import mask_record_data, readable_field_ids
from policy.resolution import GrantDecision
from records.access import queryset_for_record_scope
from records.canonical import canonical_field_id
from records.models import EntityRecord
from records.query_compile import compile_record_query
from records.query_cursor import (
    apply_query_cursor,
    cursor_values_for,
    decode_query_cursor,
    encode_query_cursor,
    query_fingerprint,
)
from records.query_limits import query_statement_timeout, throttle_query
from records.query_lookups import assemble_query_item_lookups
from tenancy.models import Membership, Organization


def query_entity_records(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    entity_id: UUID,
    request: Any,
) -> dict[str, Any]:
    throttle_query(organization_id=organization.id, actor_id=actor.id)
    with query_statement_timeout():
        entity = Entity.objects.filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        ).first()
        if entity is None:
            raise ValidationError({"entity": "Entity not found."})
        fields = _query_fields(organization=organization, entity=entity)
        _reject_unreadable_query_fields(
            request,
            membership=membership,
            fields=fields,
        )
        scoped = queryset_for_record_scope(
            EntityRecord.objects.filter(
                organization=organization,
                entity=entity,
                deleted_at__isnull=True,
            ),
            organization=organization,
            actor=actor,
            decision=decision,
        )
        compiled, canonical = compile_record_query(scoped, request, fields=fields)
        compiled = _apply_text_search(
            compiled,
            search=canonical["search"],
            membership=membership,
            fields=fields,
        )
        fingerprint = query_fingerprint(canonical)
        total = compiled.count()
        if canonical["cursor"] is not None:
            decoded = decode_query_cursor(
                canonical["cursor"],
                organization_id=organization.id,
                actor_id=actor.id,
                policy_revision=organization.policy_revision,
                entity_id=entity.id,
                fingerprint=fingerprint,
            )
            compiled = apply_query_cursor(
                compiled,
                sort=canonical["sort"],
                cursor=decoded,
            )
        page = list(compiled[: canonical["pageSize"] + 1])
        has_more = len(page) > canonical["pageSize"]
        records = page[: canonical["pageSize"]]
        readable = readable_field_ids(
            membership=membership,
            field_ids=_readable_mask_field_ids(fields=fields, records=records),
        )
        items = []
        for record in records:
            data = mask_record_data(
                membership=membership,
                data=record.data,
                readable=readable,
            )
            if canonical["select"] is not None:
                data = {key: value for key, value in data.items() if key in canonical["select"]}
            item = {
                "id": str(record.id),
                "recordVersion": record.record_version,
                "schemaVersionId": str(record.schema_version_id),
                "data": data,
            }
            if canonical["relationshipDepth"] == 1:
                item["lookups"] = assemble_query_item_lookups(
                    organization=organization,
                    actor=actor,
                    membership=membership,
                    data=data,
                    fields=fields,
                )
            items.append(item)
        next_cursor = None
        if has_more and records:
            last = records[-1]
            next_cursor = encode_query_cursor(
                {
                    "organizationId": str(organization.id),
                    "actorId": str(actor.id),
                    "policyRevision": organization.policy_revision,
                    "entityId": str(entity.id),
                    "fingerprint": fingerprint,
                    "id": str(last.id),
                    "values": cursor_values_for(last, canonical["sort"]),
                }
            )
        return {
            "items": items,
            "total": total,
            "pageSize": canonical["pageSize"],
            "hasMore": has_more,
            "nextCursor": next_cursor,
        }


def _readable_mask_field_ids(
    *,
    fields: list[dict[str, Any]],
    records: list[EntityRecord],
) -> list[UUID]:
    field_ids: list[UUID] = []
    seen: set[UUID] = set()
    for field in fields:
        field_id = UUID(field["id"])
        if field_id not in seen:
            seen.add(field_id)
            field_ids.append(field_id)
    for record in records:
        if not isinstance(record.data, dict):
            continue
        for raw_key in record.data:
            try:
                field_id = UUID(canonical_field_id(raw_key))
            except ValidationError:
                continue
            if field_id not in seen:
                seen.add(field_id)
                field_ids.append(field_id)
    return field_ids


def _query_fields(*, organization: Organization, entity: Entity) -> list[dict[str, Any]]:
    fields: list[dict[str, Any]] = []
    for field in EntityField.objects.filter(organization=organization, entity=entity).exclude(
        status=EntityField.Status.ARCHIVED
    ):
        option_ids = [
            str(option_id)
            for option_id in EntityFieldOption.objects.filter(
                organization=organization,
                field=field,
            ).values_list("id", flat=True)
        ]
        fields.append(
            {
                "id": str(field.id),
                "type": field.field_type,
                "status": field.status,
                "configuration": field.configuration,
                "optionIds": option_ids,
                "searchable": field.searchable,
            }
        )
    return fields


def _apply_text_search(
    queryset,
    *,
    search: str | None,
    membership: Membership,
    fields: list[dict[str, Any]],
):  # type: ignore[no-untyped-def]
    if not search:
        return queryset
    readable = readable_field_ids(
        membership=membership,
        field_ids=[UUID(field["id"]) for field in fields],
    )
    predicate = Q()
    matched = False
    annotations = {}
    for field in fields:
        if field.get("searchable") and is_text_family(field["type"]) and field["id"] in readable:
            alias = f"_s_{field['id'].replace('-', '')}"
            annotations[alias] = KeyTextTransform(field["id"], "data")
            predicate |= Q(**{f"{alias}__contains": search})
            matched = True
    if not matched:
        return queryset.none()
    return queryset.annotate(**annotations).filter(predicate)


def _reject_unreadable_query_fields(
    request: Any,
    *,
    membership: Membership,
    fields: list[dict[str, Any]],
) -> None:
    if not isinstance(request, dict):
        return
    referenced = _referenced_field_ids(request)
    if not referenced:
        return
    readable = readable_field_ids(
        membership=membership,
        field_ids=[UUID(field["id"]) for field in fields],
    )
    if any(field_id not in readable for field_id in referenced):
        raise ValidationError({"query": "Query field IDs must match configured fields."})


def _referenced_field_ids(request: dict[str, Any]) -> set[str]:
    referenced: set[str] = set()
    if isinstance(request.get("filter"), dict):
        referenced.update(_filter_field_ids(request["filter"]))
    for item in request.get("sort") or []:
        if isinstance(item, dict) and isinstance(item.get("fieldId"), str):
            referenced.add(item["fieldId"].lower())
    for item in request.get("select") or []:
        if isinstance(item, str):
            referenced.add(item.lower())
    return referenced


def _filter_field_ids(node: dict[str, Any]) -> set[str]:
    referenced: set[str] = set()
    if node.get("op") in {"and", "or", "not"}:
        for child in node.get("args") or []:
            if isinstance(child, dict):
                referenced.update(_filter_field_ids(child))
        return referenced
    left = node.get("left")
    if isinstance(left, dict) and isinstance(left.get("fieldId"), str):
        referenced.add(left["fieldId"].lower())
    right = node.get("right")
    if isinstance(right, dict) and isinstance(right.get("fieldId"), str):
        referenced.add(right["fieldId"].lower())
    return referenced
