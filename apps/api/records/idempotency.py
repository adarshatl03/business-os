from __future__ import annotations

import hashlib
import json
import re
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request

from identity.models import User
from records.models import IdempotencyReceipt
from tenancy.models import Organization

IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9._-]{8,128}$")
RECEIPT_TTL = timedelta(days=7)
RECORD_CREATE = "record.create"


def require_idempotency_key(request: Request) -> str:
    raw = request.headers.get("Idempotency-Key", "")
    if not isinstance(raw, str) or not IDEMPOTENCY_KEY.fullmatch(raw):
        raise ValidationError(
            {
                "Idempotency-Key": (
                    "Provide an Idempotency-Key of 8 to 128 letters, digits, '.', '_' or '-'."
                )
            }
        )
    return raw


def hash_record_create(
    *,
    entity_id: UUID,
    schema_version_id: UUID,
    data: Any,
) -> str:
    payload = {
        "entityId": str(entity_id),
        "schemaVersionId": str(schema_version_id),
        "data": data,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def lookup_receipt(
    *,
    organization: Organization,
    actor: User,
    operation: str,
    key: str,
) -> IdempotencyReceipt | None:
    receipt = (
        IdempotencyReceipt.objects.select_for_update()
        .filter(
            organization=organization,
            actor=actor,
            operation=operation,
            key=key,
        )
        .first()
    )
    if receipt is None:
        return None
    if receipt.expires_at <= timezone.now():
        receipt.delete()
        return None
    return receipt


def store_receipt(
    *,
    organization: Organization,
    actor: User,
    operation: str,
    key: str,
    request_hash: str,
    resource_id: UUID,
) -> IdempotencyReceipt:
    return IdempotencyReceipt.objects.create(
        organization=organization,
        actor=actor,
        operation=operation,
        key=key,
        request_hash=request_hash,
        resource_type="entity_record",
        resource_id=resource_id,
        expires_at=timezone.now() + RECEIPT_TTL,
    )
