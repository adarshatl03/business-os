"""Classify draft schema changes against the published snapshot."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from applications.models import Application
from applications.publish import _entity_schema
from entities.field_dependencies import scan_field_dependencies
from entities.models import Entity, EntityField
from tenancy.models import Organization

COMPATIBLE = "compatible"
MIGRATION_REQUIRED = "migration_required"
BLOCKED = "blocked"
CLASS_RANK = {COMPATIBLE: 0, MIGRATION_REQUIRED: 1, BLOCKED: 2}
DISPLAY_KEYS = {
    "label",
    "description",
    "searchable",
    "indexed",
    "sortOrder",
    "status",
    "alias",
    "readOnly",
    "default",
}


def classify_application_schema_changes(
    *,
    organization: Organization,
    application_id: UUID,
) -> dict[str, Any]:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    changes: list[dict[str, str]] = []
    entities = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).order_by("id")
    )
    for entity in entities:
        published = entity.active_version.schema if entity.active_version_id else None
        draft = _entity_schema(organization=organization, entity=entity)
        changes.extend(
            classify_entity_schema_changes(
                organization=organization,
                entity=entity,
                published=published,
                draft=draft,
            )
        )
    classification = COMPATIBLE
    for change in changes:
        if CLASS_RANK[change["classification"]] > CLASS_RANK[classification]:
            classification = change["classification"]
    return {
        "applicationId": application.id,
        "draftRevision": application.draft_revision,
        "classification": classification,
        "compatible": classification == COMPATIBLE,
        "changes": changes,
    }


def classify_entity_schema_changes(
    *,
    organization: Organization,
    entity: Entity,
    published: dict[str, Any] | None,
    draft: dict[str, Any],
) -> list[dict[str, str]]:
    if not isinstance(published, dict):
        return []
    published_fields = _fields_by_id(published)
    draft_fields = _fields_by_id(draft)
    changes: list[dict[str, str]] = []
    for field_id, draft_field in draft_fields.items():
        published_field = published_fields.get(field_id)
        if published_field is None:
            classification = MIGRATION_REQUIRED if draft_field.get("required") else COMPATIBLE
            changes.append(
                _change(
                    entity_id=entity.id,
                    field_id=field_id,
                    kind="addRequiredField" if draft_field.get("required") else "addOptionalField",
                    classification=classification,
                    reason=(
                        "New required fields need a migration before publish."
                        if draft_field.get("required")
                        else "New optional fields are compatible."
                    ),
                )
            )
            continue
        changes.extend(
            _classify_existing_field(
                entity_id=entity.id,
                field_id=field_id,
                published=published_field,
                draft=draft_field,
            )
        )
    for field_id in published_fields:
        if field_id in draft_fields:
            continue
        live = EntityField.objects.filter(
            organization=organization,
            entity=entity,
            pk=field_id,
        ).first()
        blocked = False
        if live is not None:
            blocked = not scan_field_dependencies(
                organization=organization,
                entity=entity,
                field=live,
            )["canArchive"]
        changes.append(
            _change(
                entity_id=entity.id,
                field_id=field_id,
                kind="archiveReferencedField" if blocked else "archiveUnusedField",
                classification=BLOCKED if blocked else COMPATIBLE,
                reason=(
                    "Referenced fields cannot be archived."
                    if blocked
                    else "Unused archived fields remain historically readable."
                ),
            )
        )
    return changes


def _classify_existing_field(
    *,
    entity_id: UUID,
    field_id: str,
    published: dict[str, Any],
    draft: dict[str, Any],
) -> list[dict[str, str]]:
    changes: list[dict[str, str]] = []
    if published.get("fieldType") != draft.get("fieldType"):
        changes.append(
            _change(
                entity_id=entity_id,
                field_id=field_id,
                kind="typeChange",
                classification=MIGRATION_REQUIRED,
                reason="Field type changes require a reviewed migration.",
            )
        )
    if published.get("configuration") != draft.get("configuration"):
        kind = (
            "relationshipTarget"
            if draft.get("fieldType") == "lookup"
            else "precisionOrConfiguration"
        )
        changes.append(
            _change(
                entity_id=entity_id,
                field_id=field_id,
                kind=kind,
                classification=MIGRATION_REQUIRED,
                reason="Configuration, precision or relationship changes require a migration.",
            )
        )
    if not published.get("required") and draft.get("required"):
        changes.append(
            _change(
                entity_id=entity_id,
                field_id=field_id,
                kind="required",
                classification=MIGRATION_REQUIRED,
                reason="Making a field required needs a backfill or migration.",
            )
        )
    if not published.get("unique") and draft.get("unique"):
        changes.append(
            _change(
                entity_id=entity_id,
                field_id=field_id,
                kind="unique",
                classification=MIGRATION_REQUIRED,
                reason="Adding uniqueness needs a migration of existing values.",
            )
        )
    if published.get("validation") != draft.get("validation"):
        changes.append(
            _change(
                entity_id=entity_id,
                field_id=field_id,
                kind="validation",
                classification=MIGRATION_REQUIRED,
                reason="Validation changes can invalidate stored records.",
            )
        )
    published_options = _options_by_id(published)
    draft_options = _options_by_id(draft)
    for option_id, draft_option in draft_options.items():
        published_option = published_options.get(option_id)
        if published_option is None:
            changes.append(
                _change(
                    entity_id=entity_id,
                    field_id=field_id,
                    kind="addOption",
                    classification=COMPATIBLE,
                    reason="New choice options are compatible.",
                )
            )
            continue
        if published_option.get("label") != draft_option.get("label"):
            changes.append(
                _change(
                    entity_id=entity_id,
                    field_id=field_id,
                    kind="renameOption",
                    classification=COMPATIBLE,
                    reason="Option labels are display-only.",
                )
            )
        if published_option.get("status") != draft_option.get("status"):
            changes.append(
                _change(
                    entity_id=entity_id,
                    field_id=field_id,
                    kind="archiveOption",
                    classification=COMPATIBLE,
                    reason="Archived options remain on historical records.",
                )
            )
    if any(published.get(key) != draft.get(key) for key in DISPLAY_KEYS):
        changes.append(
            _change(
                entity_id=entity_id,
                field_id=field_id,
                kind="display",
                classification=COMPATIBLE,
                reason="Labels and display metadata do not rewrite stored values.",
            )
        )
    return changes


def _fields_by_id(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    fields = schema.get("fields")
    if not isinstance(fields, list):
        return {}
    mapped: dict[str, dict[str, Any]] = {}
    for item in fields:
        if isinstance(item, dict) and item.get("id"):
            mapped[str(item["id"])] = item
    return mapped


def _options_by_id(field: dict[str, Any]) -> dict[str, dict[str, Any]]:
    mapped: dict[str, dict[str, Any]] = {}
    for item in field.get("options") or []:
        if isinstance(item, dict) and item.get("id"):
            mapped[str(item["id"])] = item
    return mapped


def _change(
    *,
    entity_id: UUID,
    field_id: str,
    kind: str,
    classification: str,
    reason: str,
) -> dict[str, str]:
    return {
        "entityId": str(entity_id),
        "fieldId": field_id,
        "kind": kind,
        "classification": classification,
        "reason": reason,
    }
