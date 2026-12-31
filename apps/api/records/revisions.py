from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from audit.models import AuditEvent
from identity.models import User
from policy.field_masks import mask_record_data, readable_field_ids
from records.models import EntityRecord, RecordRevision
from tenancy.models import Membership, Organization

HISTORY_LIMIT = 100


def build_revision_diff(
    *,
    before: dict[str, Any],
    after: dict[str, Any],
    deleted_before: bool,
    deleted_after: bool,
) -> dict[str, Any]:
    diff: dict[str, Any] = {}
    for field_id in sorted(set(before) | set(after)):
        previous = before.get(field_id, None)
        current = after.get(field_id, None)
        previous_missing = field_id not in before
        current_missing = field_id not in after
        if previous_missing and current_missing:
            continue
        if not previous_missing and not current_missing and previous == current:
            continue
        diff[field_id] = {
            "before": None if previous_missing else previous,
            "after": None if current_missing else current,
            "beforeMissing": previous_missing,
            "afterMissing": current_missing,
        }
    if deleted_before != deleted_after:
        diff["deleted"] = {"before": deleted_before, "after": deleted_after}
    return diff


def append_record_revision(
    *,
    organization: Organization,
    record: EntityRecord,
    actor: User,
    event: str,
    audit_event: AuditEvent,
    previous_snapshot: dict[str, Any] | None = None,
    previous_deleted: bool = False,
    revision_id: UUID | None = None,
) -> RecordRevision:
    snapshot = dict(record.data) if isinstance(record.data, dict) else {}
    before = previous_snapshot if isinstance(previous_snapshot, dict) else {}
    revision = RecordRevision(
        id=revision_id or uuid4(),
        organization=organization,
        record=record,
        entity=record.entity,
        schema_version=record.schema_version,
        record_version=record.record_version,
        event=event,
        snapshot=snapshot,
        diff=build_revision_diff(
            before=before,
            after=snapshot,
            deleted_before=previous_deleted,
            deleted_after=record.deleted_at is not None,
        ),
        actor=actor,
        audit_event=audit_event,
    )
    revision.save()
    return revision


def previous_revision_state(
    *,
    organization: Organization,
    record: EntityRecord,
) -> tuple[dict[str, Any], bool]:
    previous = (
        RecordRevision.objects.filter(organization=organization, record=record)
        .order_by("-record_version")
        .first()
    )
    if previous is None:
        stored = record.data if isinstance(record.data, dict) else {}
        return dict(stored), record.deleted_at is not None
    snapshot = previous.snapshot if isinstance(previous.snapshot, dict) else {}
    deleted = previous.event == RecordRevision.Event.DELETE
    return dict(snapshot), deleted


def list_record_history(
    *,
    organization: Organization,
    record: EntityRecord,
    membership: Membership,
) -> list[dict[str, Any]]:
    revisions = list(
        RecordRevision.objects.filter(organization=organization, record=record).order_by(
            "-record_version",
            "-created_at",
        )[:HISTORY_LIMIT]
    )
    items: list[dict[str, Any]] = []
    for revision in revisions:
        snapshot = mask_record_data(membership=membership, data=revision.snapshot)
        diff = _mask_revision_diff(membership=membership, diff=revision.diff)
        items.append(
            {
                "id": revision.id,
                "recordId": revision.record_id,
                "recordVersion": revision.record_version,
                "schemaVersionId": revision.schema_version_id,
                "event": revision.event,
                "snapshot": snapshot,
                "diff": diff,
                "actorId": revision.actor_id,
                "auditEventId": revision.audit_event_id,
                "createdAt": revision.created_at,
            }
        )
    return items


def _mask_revision_diff(*, membership: Membership, diff: Any) -> dict[str, Any]:
    if not isinstance(diff, dict):
        return {}
    masked: dict[str, Any] = {}
    field_ids: list[UUID] = []
    for key in diff:
        if key == "deleted":
            continue
        try:
            field_ids.append(UUID(str(key)))
        except ValueError:
            continue
    readable = readable_field_ids(membership=membership, field_ids=field_ids)
    for field_id, change in diff.items():
        if field_id == "deleted":
            masked["deleted"] = change
            continue
        if str(field_id) in readable:
            masked[str(field_id)] = change
    return masked
