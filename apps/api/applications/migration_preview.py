"""Read-only schema migration dry-run and explicit approval."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from applications.exceptions import DraftRevisionConflict
from applications.models import Application, SchemaMigrationPreview
from applications.schema_compat import BLOCKED, classify_application_schema_changes
from audit.services import append_audit_event
from entities.models import Entity, EntityField
from entities.system_fields import is_system_family
from identity.models import User
from records.models import EntityRecord, RecordLink
from records.validation import validate_record_write
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization

SCAN_LIMIT = 10_000
ISSUE_CAP = 100


def preview_schema_migration(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
) -> dict[str, Any]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = (
            Application.objects.select_for_update()
            .filter(organization=organization, pk=application_id)
            .first()
        )
        if application is None:
            raise ValidationError({"application": "Application not found."})
        if application.draft_revision != expected_draft_revision:
            raise DraftRevisionConflict()
        report = _build_report(organization=organization, application=application)
        checksum = _checksum(report)
        preview = SchemaMigrationPreview(
            organization=organization,
            application=application,
            draft_revision=application.draft_revision,
            report=report,
            checksum=checksum,
            created_by=actor,
        )
        preview.full_clean()
        preview.save()
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="application",
            target_id=application.id,
            event="application.migration.preview",
            after={
                "previewId": str(preview.id),
                "draftRevision": application.draft_revision,
                "classification": report["classification"],
                "invalidRowCount": report["invalidRowCount"],
                "checksum": checksum,
            },
        )
        return _preview_payload(preview)


def approve_schema_migration(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    preview_id: UUID,
    expected_draft_revision: int,
) -> dict[str, Any]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = (
            Application.objects.select_for_update()
            .filter(organization=organization, pk=application_id)
            .first()
        )
        if application is None:
            raise ValidationError({"application": "Application not found."})
        if application.draft_revision != expected_draft_revision:
            raise DraftRevisionConflict()
        preview = (
            SchemaMigrationPreview.objects.select_for_update()
            .filter(
                organization=organization,
                application=application,
                pk=preview_id,
            )
            .first()
        )
        if preview is None:
            raise ValidationError({"preview": "Preview not found."})
        if preview.draft_revision != application.draft_revision:
            raise DraftRevisionConflict()
        if preview.report.get("classification") == BLOCKED:
            raise ValidationError({"preview": "Blocked schema changes cannot be approved."})
        if preview.approved_at is None:
            preview.approved_by = actor
            preview.approved_at = timezone.now()
            preview.full_clean()
            preview.save(update_fields=["approved_by", "approved_at"])
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="application",
                target_id=application.id,
                event="application.migration.approve",
                after={
                    "previewId": str(preview.id),
                    "draftRevision": preview.draft_revision,
                    "checksum": preview.checksum,
                },
            )
        return _preview_payload(preview)


def _build_report(*, organization: Organization, application: Application) -> dict[str, Any]:
    classification = classify_application_schema_changes(
        organization=organization,
        application_id=application.id,
    )
    entities = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).order_by("id")
    )
    issues: dict[tuple[str, str, str], dict[str, Any]] = {}
    backfill: dict[tuple[str, str, str], dict[str, Any]] = {}
    impacted = 0
    invalid_rows = 0
    scanned = 0
    for entity in entities:
        remaining = SCAN_LIMIT - scanned
        if remaining <= 0:
            raise ValidationError({"application": "Dry-run is limited to 10000 records."})
        records = list(
            EntityRecord.objects.filter(
                organization=organization,
                entity=entity,
                deleted_at__isnull=True,
            ).order_by("id")[: remaining + 1]
        )
        if len(records) > remaining:
            raise ValidationError({"application": "Dry-run is limited to 10000 records."})
        scanned += len(records)
        entity_invalid, entity_impacted = _inspect_entity(
            organization=organization,
            entity=entity,
            records=records,
            issues=issues,
            backfill=backfill,
        )
        invalid_rows += entity_invalid
        impacted += entity_impacted
    issue_list = sorted(
        issues.values(),
        key=lambda item: (item["entityId"], item["fieldId"], item["code"]),
    )
    if len(issue_list) > ISSUE_CAP:
        issue_list = issue_list[:ISSUE_CAP]
    return {
        "applicationId": str(application.id),
        "draftRevision": application.draft_revision,
        "classification": classification["classification"],
        "compatible": classification["compatible"],
        "changes": classification["changes"],
        "impactedRecordCount": impacted,
        "invalidRowCount": invalid_rows,
        "scannedRecordCount": scanned,
        "issues": issue_list,
        "suggestedBackfill": sorted(
            backfill.values(),
            key=lambda item: (item["entityId"], item["fieldId"], item["action"]),
        ),
    }


def _inspect_entity(
    *,
    organization: Organization,
    entity: Entity,
    records: list[EntityRecord],
    issues: dict[tuple[str, str, str], dict[str, Any]],
    backfill: dict[tuple[str, str, str], dict[str, Any]],
) -> tuple[int, int]:
    fields = list(
        EntityField.objects.filter(organization=organization, entity=entity)
        .exclude(status=EntityField.Status.ARCHIVED)
        .order_by("sort_order", "id")
    )
    writable_ids = [
        str(field.id)
        for field in fields
        if not field.read_only and not is_system_family(field.field_type)
    ]
    unique_fields = [field for field in fields if field.unique]
    unique_records: dict[str, dict[str, list[str]]] = {
        str(field.id): defaultdict(list) for field in unique_fields
    }
    published = entity.active_version.schema if entity.active_version_id else {}
    published_targets = _lookup_targets(published)
    invalid_ids: set[str] = set()
    impacted_ids: set[str] = set()
    for record in records:
        data = record.data if isinstance(record.data, dict) else {}
        payload = {field_id: data[field_id] for field_id in writable_ids if field_id in data}
        for field in unique_fields:
            value = data.get(str(field.id))
            if value in (None, "", []):
                continue
            unique_records[str(field.id)][_canonical_key(value)].append(str(record.id))
        try:
            validate_record_write(
                organization=organization,
                entity=entity,
                payload=payload,
                schema_version=None,
                stored=payload,
            )
        except ValidationError as exc:
            invalid_ids.add(str(record.id))
            impacted_ids.add(str(record.id))
            for field_id, message in _error_items(exc):
                code = "REQUIRED" if "required" in message.lower() else "INVALID"
                _add_issue(
                    issues,
                    entity_id=str(entity.id),
                    field_id=field_id,
                    code=code,
                    message=message,
                )
                if code == "REQUIRED":
                    _add_backfill(
                        backfill,
                        entity_id=str(entity.id),
                        field_id=field_id,
                        action="backfill",
                        reason="Existing records need a value before this field can be required.",
                    )
                else:
                    _add_backfill(
                        backfill,
                        entity_id=str(entity.id),
                        field_id=field_id,
                        action="rewrite",
                        reason="Existing values must be rewritten to match the draft schema.",
                    )
        for field in fields:
            if field.field_type != "lookup":
                continue
            published_target = published_targets.get(str(field.id))
            draft_target = (field.configuration or {}).get("targetEntityId")
            if not published_target or published_target == draft_target:
                continue
            broken = RecordLink.objects.filter(
                organization=organization,
                source_record=record,
                source_field=field,
            ).exclude(target_entity_id=draft_target)
            if broken.exists():
                invalid_ids.add(str(record.id))
                impacted_ids.add(str(record.id))
                _add_issue(
                    issues,
                    entity_id=str(entity.id),
                    field_id=str(field.id),
                    code="RELATIONSHIP_TARGET",
                    message="Stored lookup targets do not match the draft relationship.",
                )
                _add_backfill(
                    backfill,
                    entity_id=str(entity.id),
                    field_id=str(field.id),
                    action="relink",
                    reason="Relink records to the draft lookup target.",
                )
        if str(record.id) not in invalid_ids and _record_impacted(data, fields, published):
            impacted_ids.add(str(record.id))
    for field in unique_fields:
        colliding_ids = [
            record_id
            for record_ids in unique_records[str(field.id)].values()
            if len(record_ids) > 1
            for record_id in record_ids
        ]
        collisions = len(colliding_ids)
        if collisions:
            invalid_ids.update(colliding_ids)
            impacted_ids.update(colliding_ids)
            _add_issue(
                issues,
                entity_id=str(entity.id),
                field_id=str(field.id),
                code="UNIQUE_CONFLICT",
                message="Existing values are not unique.",
                count=collisions,
            )
            _add_backfill(
                backfill,
                entity_id=str(entity.id),
                field_id=str(field.id),
                action="deduplicate",
                reason="Resolve duplicate values before uniqueness can be published.",
                count=collisions,
            )
    return len(invalid_ids), len(impacted_ids | invalid_ids)


def _record_impacted(
    data: dict[str, Any],
    fields: list[EntityField],
    published: dict[str, Any],
) -> bool:
    published_ids = {
        str(item.get("id"))
        for item in (published.get("fields") or [])
        if isinstance(item, dict) and item.get("id")
    }
    for field in fields:
        if str(field.id) not in published_ids and str(field.id) not in data:
            return True
        if field.required and data.get(str(field.id)) in (None, "", []):
            return True
    return False


def _lookup_targets(schema: dict[str, Any]) -> dict[str, str]:
    mapped: dict[str, str] = {}
    for item in schema.get("fields") or []:
        if not isinstance(item, dict) or item.get("fieldType") != "lookup":
            continue
        configuration = item.get("configuration") or {}
        target = configuration.get("targetEntityId")
        if item.get("id") and target:
            mapped[str(item["id"])] = str(target)
    return mapped


def _error_items(exc: ValidationError) -> list[tuple[str, str]]:
    if hasattr(exc, "message_dict"):
        items: list[tuple[str, str]] = []
        for field_id, messages in exc.message_dict.items():
            if isinstance(messages, (list, tuple)):
                message = str(messages[0]) if messages else "Invalid value."
            else:
                message = str(messages)
            items.append((str(field_id), message))
        return items
    return [("data", message) for message in exc.messages]


def _add_issue(
    issues: dict[tuple[str, str, str], dict[str, Any]],
    *,
    entity_id: str,
    field_id: str,
    code: str,
    message: str,
    count: int = 1,
) -> None:
    key = (entity_id, field_id, code)
    current = issues.get(key)
    if current is None:
        issues[key] = {
            "entityId": entity_id,
            "fieldId": field_id,
            "code": code,
            "count": count,
            "message": message,
        }
        return
    current["count"] += count


def _add_backfill(
    backfill: dict[tuple[str, str, str], dict[str, Any]],
    *,
    entity_id: str,
    field_id: str,
    action: str,
    reason: str,
    count: int = 1,
) -> None:
    key = (entity_id, field_id, action)
    current = backfill.get(key)
    if current is None:
        backfill[key] = {
            "entityId": entity_id,
            "fieldId": field_id,
            "action": action,
            "count": count,
            "reason": reason,
        }
        return
    current["count"] += count


def _canonical_key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _checksum(report: dict[str, Any]) -> str:
    encoded = json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def _preview_payload(preview: SchemaMigrationPreview) -> dict[str, Any]:
    report = dict(preview.report)
    report.update(
        {
            "previewId": preview.id,
            "approved": preview.approved_at is not None,
            "checksum": preview.checksum,
        }
    )
    return report
