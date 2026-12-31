from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Q, QuerySet

from records.models import EntityRecord
from records.query_compile import _alias

CURSOR_SALT = "records.query.cursor"
CURSOR_MAX_AGE_SECONDS = 3600


def query_fingerprint(canonical: dict[str, Any]) -> str:
    payload = {
        "filter": canonical["filter"],
        "search": canonical.get("search"),
        "sort": canonical["sort"],
        "select": canonical["select"],
        "pageSize": canonical["pageSize"],
        "relationshipDepth": canonical["relationshipDepth"],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def encode_query_cursor(payload: dict[str, Any]) -> str:
    return signing.dumps(payload, salt=CURSOR_SALT, compress=True)


def decode_query_cursor(
    token: str,
    *,
    organization_id: UUID,
    actor_id: UUID,
    policy_revision: int,
    entity_id: UUID,
    fingerprint: str,
) -> dict[str, Any]:
    try:
        payload = signing.loads(token, salt=CURSOR_SALT, max_age=CURSOR_MAX_AGE_SECONDS)
    except signing.BadSignature as exc:
        raise ValidationError({"cursor": "Enter a valid query cursor."}) from exc
    expected = {
        "organizationId": str(organization_id),
        "actorId": str(actor_id),
        "policyRevision": policy_revision,
        "entityId": str(entity_id),
        "fingerprint": fingerprint,
    }
    mismatched = not isinstance(payload, dict) or any(
        payload.get(key) != value for key, value in expected.items()
    )
    if mismatched:
        raise ValidationError({"cursor": "Enter a valid query cursor."})
    if "id" not in payload or "values" not in payload:
        raise ValidationError({"cursor": "Enter a valid query cursor."})
    return payload


def apply_query_cursor(
    queryset: QuerySet[EntityRecord],
    *,
    sort: list[dict[str, str]],
    cursor: dict[str, Any],
) -> QuerySet[EntityRecord]:
    last_id = cursor["id"]
    values = cursor["values"]
    if not isinstance(values, list) or len(values) != len(sort):
        raise ValidationError({"cursor": "Enter a valid query cursor."})
    return queryset.filter(_after_cursor_q(sort, values, last_id))


def cursor_values_for(record: EntityRecord, sort: list[dict[str, str]]) -> list[Any]:
    values: list[Any] = []
    for item in sort:
        values.append(getattr(record, _alias(item["fieldId"])))
    return values


def _after_cursor_q(sort: list[dict[str, str]], values: list[Any], last_id: str) -> Q:
    clauses = Q()
    equal_prefix = Q()
    for index, item in enumerate(sort):
        alias = _alias(item["fieldId"])
        clauses |= equal_prefix & _strictly_after(
            alias,
            values[index],
            direction=item["direction"],
        )
        equal_prefix &= _equal_or_both_null(alias, values[index])
    clauses |= equal_prefix & Q(id__gt=last_id)
    return clauses


def _equal_or_both_null(alias: str, value: Any) -> Q:
    if value is None:
        return Q(**{f"{alias}__isnull": True})
    return Q(**{alias: value})


def _strictly_after(alias: str, value: Any, *, direction: str) -> Q:
    is_null = Q(**{f"{alias}__isnull": True})
    if value is None:
        return Q(pk__in=[])
    if direction == "desc":
        return (Q(**{f"{alias}__lt": value}) & ~is_null) | is_null
    return (Q(**{f"{alias}__gt": value}) & ~is_null) | is_null
