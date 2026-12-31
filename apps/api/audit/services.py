from __future__ import annotations

import secrets
from typing import Any
from uuid import UUID

from django.utils import timezone

from audit.context import current_request_id
from audit.models import AuditEvent
from audit.redaction import redact_audit_value
from identity.models import User
from tenancy.models import Organization


def append_audit_event(
    *,
    organization: Organization,
    actor: User | None,
    target_type: str,
    target_id: UUID,
    event: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    reason: str = "",
    request_id: str | None = None,
) -> AuditEvent:
    resolved_request_id = (request_id or current_request_id() or secrets.token_hex(16)).strip()
    row = AuditEvent(
        organization=organization,
        actor=actor,
        target_type=target_type,
        target_id=target_id,
        event=event,
        occurred_at=timezone.now(),
        request_id=resolved_request_id,
        before=redact_audit_value(before or {}),
        after=redact_audit_value(after or {}),
        reason=reason,
    )
    row.full_clean()
    row.save()
    return row
