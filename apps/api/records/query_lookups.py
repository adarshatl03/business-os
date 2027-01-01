from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Q

from entities.models import Entity, EntityField
from entities.text_fields import is_text_family
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import readable_field_ids
from policy.resolution import AuthorizationTarget
from records.access import queryset_for_record_scope
from records.models import EntityRecord
from records.query_limits import query_statement_timeout, throttle_query
from records.query_request import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from tenancy.models import Membership, Organization

LOOKUP_CURSOR_SALT = "records.lookup.cursor"
LOOKUP_CURSOR_MAX_AGE_SECONDS = 3600


def search_user_lookups(
    *,
    organization: Organization,
    membership: Membership,
    search: str | None = None,
    page_size: int = DEFAULT_PAGE_SIZE,
    cursor: str | None = None,
) -> dict[str, Any]:
    inactive = (
        membership.organization_id != organization.id
        or membership.status != Membership.Status.ACTIVE
    )
    if inactive:
        raise ValidationError({"lookup": "Lookup search requires an active membership."})
    page_size = _page_size(page_size)
    search = _search(search)
    fingerprint = _lookup_fingerprint(
        kind="user",
        entity_id=None,
        search=search,
        page_size=page_size,
    )
    members = Membership.objects.filter(
        organization=organization,
        status=Membership.Status.ACTIVE,
    ).select_related("user")
    if search:
        members = members.filter(user__email__icontains=search)
    if cursor:
        decoded = _decode_lookup_cursor(
            cursor,
            organization=organization,
            actor_id=membership.user_id,
            kind="user",
            entity_id=None,
            fingerprint=fingerprint,
        )
        members = members.filter(
            Q(user__email__gt=decoded["label"])
            | Q(user__email=decoded["label"], id__gt=decoded["id"])
        )
    ordered = list(members.order_by("user__email", "id")[: page_size + 1])
    page = ordered[:page_size]
    has_more = len(ordered) > page_size
    next_cursor = None
    if has_more and page:
        last = page[-1]
        next_cursor = _encode_lookup_cursor(
            organization=organization,
            actor_id=membership.user_id,
            kind="user",
            entity_id=None,
            fingerprint=fingerprint,
            last_id=str(last.id),
            last_label=last.user.email,
        )
    return {
        "items": [
            {
                "id": str(item.user_id),
                "label": item.user.email,
                "missing": False,
            }
            for item in page
        ],
        "pageSize": page_size,
        "hasMore": has_more,
        "nextCursor": next_cursor,
    }


def resolve_user_lookup(
    *,
    organization: Organization,
    user_id: UUID,
) -> dict[str, Any]:
    membership = (
        Membership.objects.filter(
            organization=organization,
            user_id=user_id,
            status=Membership.Status.ACTIVE,
        )
        .select_related("user")
        .first()
    )
    if membership is None:
        return {"id": str(user_id), "label": None, "missing": True}
    return {"id": str(user_id), "label": membership.user.email, "missing": False}


def search_record_lookups(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    entity_id: UUID,
    search: str | None = None,
    page_size: int = DEFAULT_PAGE_SIZE,
    cursor: str | None = None,
) -> dict[str, Any]:
    entity = Entity.objects.filter(
        organization=organization,
        pk=entity_id,
        status=Entity.Status.ACTIVE,
    ).first()
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    decision = authorize(
        membership=membership,
        action="record.read",
        target=AuthorizationTarget(organization_id=organization.id, entity_id=entity.id),
    )
    if not decision.allowed:
        raise ValidationError({"lookup": "Lookup search is not permitted."})
    throttle_query(organization_id=organization.id, actor_id=actor.id)
    page_size = _page_size(page_size)
    search = _search(search)
    fingerprint = _lookup_fingerprint(
        kind="record",
        entity_id=entity.id,
        search=search,
        page_size=page_size,
    )
    with query_statement_timeout():
        queryset = queryset_for_record_scope(
            EntityRecord.objects.filter(
                organization=organization,
                entity=entity,
                deleted_at__isnull=True,
            ),
            organization=organization,
            actor=actor,
            decision=decision,
        )
        label_fields = _label_fields(
            organization=organization,
            entity=entity,
            membership=membership,
        )
        if search:
            queryset = _filter_labels(queryset, label_fields, search)
        if cursor:
            decoded = _decode_lookup_cursor(
                cursor,
                organization=organization,
                actor_id=actor.id,
                kind="record",
                entity_id=entity.id,
                fingerprint=fingerprint,
            )
            queryset = queryset.filter(id__gt=decoded["id"])
        ordered = list(queryset.order_by("id")[: page_size + 1])
        page = ordered[:page_size]
        has_more = len(ordered) > page_size
        next_cursor = None
        if has_more and page:
            next_cursor = _encode_lookup_cursor(
                organization=organization,
                actor_id=actor.id,
                kind="record",
                entity_id=entity.id,
                fingerprint=fingerprint,
                last_id=str(page[-1].id),
                last_label=None,
            )
        return {
            "items": [_record_item(record, label_fields) for record in page],
            "pageSize": page_size,
            "hasMore": has_more,
            "nextCursor": next_cursor,
        }


def resolve_record_lookup(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    record_id: UUID,
) -> dict[str, Any]:
    decision = authorize(
        membership=membership,
        action="record.read",
        target=AuthorizationTarget(organization_id=organization.id, record_id=record_id),
    )
    record = (
        queryset_for_record_scope(
            EntityRecord.objects.filter(organization=organization, deleted_at__isnull=True),
            organization=organization,
            actor=actor,
            decision=decision,
        )
        .filter(pk=record_id)
        .first()
    )
    if record is None:
        return {"id": str(record_id), "label": None, "missing": True}
    label_fields = _label_fields(
        organization=organization,
        entity=record.entity,
        membership=membership,
    )
    return _record_item(record, label_fields)


def assemble_query_item_lookups(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    data: dict[str, Any],
    fields: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    displays: dict[str, dict[str, Any]] = {}
    user_cache: dict[UUID, dict[str, Any]] = {}
    record_cache: dict[UUID, dict[str, Any]] = {}
    for field in fields:
        field_id = str(field["id"])
        field_type = str(field.get("type") or "")
        if field_type not in {"lookup", "user", "created_by", "updated_by"}:
            continue
        raw_value = data.get(field_id)
        if not isinstance(raw_value, str) or not raw_value:
            continue
        try:
            target_id = UUID(raw_value)
        except ValueError:
            displays[field_id] = {"id": raw_value, "label": None, "missing": True}
            continue
        if field_type in {"user", "created_by", "updated_by"}:
            cached = user_cache.get(target_id)
            if cached is None:
                cached = resolve_user_lookup(
                    organization=organization,
                    user_id=target_id,
                )
                user_cache[target_id] = cached
            displays[field_id] = cached
            continue
        cached = record_cache.get(target_id)
        if cached is None:
            cached = resolve_record_lookup(
                organization=organization,
                actor=actor,
                membership=membership,
                record_id=target_id,
            )
            record_cache[target_id] = cached
        displays[field_id] = cached
    return displays


def _page_size(value: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1 or value > MAX_PAGE_SIZE:
        raise ValidationError({"pageSize": "pageSize must be between 1 and 100."})
    return value


def _search(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value) > 200:
        raise ValidationError({"search": "search accepts at most 200 characters."})
    return value


def _lookup_fingerprint(
    *,
    kind: str,
    entity_id: UUID | None,
    search: str | None,
    page_size: int,
) -> str:
    payload = {
        "kind": kind,
        "entityId": None if entity_id is None else str(entity_id),
        "search": search,
        "pageSize": page_size,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _encode_lookup_cursor(
    *,
    organization: Organization,
    actor_id: UUID,
    kind: str,
    entity_id: UUID | None,
    fingerprint: str,
    last_id: str,
    last_label: str | None,
) -> str:
    return signing.dumps(
        {
            "organizationId": str(organization.id),
            "actorId": str(actor_id),
            "policyRevision": organization.policy_revision,
            "kind": kind,
            "entityId": None if entity_id is None else str(entity_id),
            "fingerprint": fingerprint,
            "id": last_id,
            "label": last_label,
        },
        salt=LOOKUP_CURSOR_SALT,
        compress=True,
    )


def _decode_lookup_cursor(
    token: str,
    *,
    organization: Organization,
    actor_id: UUID,
    kind: str,
    entity_id: UUID | None,
    fingerprint: str,
) -> dict[str, Any]:
    try:
        payload = signing.loads(
            token,
            salt=LOOKUP_CURSOR_SALT,
            max_age=LOOKUP_CURSOR_MAX_AGE_SECONDS,
        )
    except signing.BadSignature as exc:
        raise ValidationError({"cursor": "Enter a valid lookup cursor."}) from exc
    expected = {
        "organizationId": str(organization.id),
        "actorId": str(actor_id),
        "policyRevision": organization.policy_revision,
        "kind": kind,
        "entityId": None if entity_id is None else str(entity_id),
        "fingerprint": fingerprint,
    }
    mismatched = not isinstance(payload, dict) or any(
        payload.get(key) != value for key, value in expected.items()
    )
    if mismatched or "id" not in payload:
        raise ValidationError({"cursor": "Enter a valid lookup cursor."})
    return payload


def _label_fields(
    *,
    organization: Organization,
    entity: Entity,
    membership: Membership,
) -> list[EntityField]:
    fields = list(
        EntityField.objects.filter(
            organization=organization,
            entity=entity,
            searchable=True,
        ).exclude(status=EntityField.Status.ARCHIVED)
    )
    readable = readable_field_ids(
        membership=membership,
        field_ids=[field.id for field in fields],
    )
    return [
        field for field in fields if str(field.id) in readable and is_text_family(field.field_type)
    ]


def _filter_labels(queryset, label_fields: list[EntityField], search: str):  # type: ignore[no-untyped-def]
    if not label_fields:
        return queryset.none()
    from django.db.models import Q
    from django.db.models.fields.json import KeyTextTransform

    predicate = Q()
    annotations = {}
    for field in label_fields:
        alias = f"_s_{str(field.id).replace('-', '')}"
        annotations[alias] = KeyTextTransform(str(field.id), "data")
        predicate |= Q(**{f"{alias}__contains": search})
    return queryset.annotate(**annotations).filter(predicate)


def _record_item(record: EntityRecord, label_fields: list[EntityField]) -> dict[str, Any]:
    label = None
    for field in label_fields:
        value = record.data.get(str(field.id))
        if isinstance(value, str) and value:
            label = value
            break
    return {"id": str(record.id), "label": label, "missing": False}
