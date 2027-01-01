"""Compatible application snapshot rollback. Never rewrites records or versions."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from applications.exceptions import DraftRevisionConflict
from applications.models import Application, ApplicationVersion
from audit.services import append_audit_event
from entities.models import Entity, EntityVersion
from forms.models import Form, FormVersion
from identity.models import User
from records.models import EntityRecord
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization
from views.models import View, ViewVersion

INCOMPATIBLE_MESSAGE = "Rollback is incompatible with current records."
ALLOWED_STATUSES = {Application.Status.PUBLISHED, Application.Status.UNPUBLISHED}


def rollback_application_version(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
    version_id: UUID,
) -> tuple[Application, ApplicationVersion]:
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
        if application.status not in ALLOWED_STATUSES:
            raise ValidationError(
                {"application": "Only a published or unpublished application can roll back."}
            )
        version = ApplicationVersion.objects.filter(
            organization=organization,
            application=application,
            pk=version_id,
        ).first()
        if version is None:
            raise ValidationError({"application": "Application not found."})
        if (
            application.status == Application.Status.PUBLISHED
            and application.active_version_id == version.id
        ):
            return application, version
        locked_entities = list(
            Entity.objects.select_for_update()
            .filter(organization=organization, application=application)
            .order_by("id")
        )
        locked_forms = list(
            Form.objects.select_for_update()
            .filter(organization=organization, application=application)
            .order_by("id")
        )
        locked_views = list(
            View.objects.select_for_update()
            .filter(organization=organization, application=application)
            .order_by("id")
        )
        target_versions = _target_entity_versions(
            organization=organization,
            version=version,
            locked_entities=locked_entities,
        )
        _assert_compatible_records(
            organization=organization,
            target_versions=target_versions,
        )
        before = {
            "status": application.status,
            "activeVersionId": (
                str(application.active_version_id) if application.active_version_id else None
            ),
            "draftRevision": application.draft_revision,
        }
        for entity, entity_version in target_versions:
            entity.active_version = entity_version
            entity.full_clean()
            entity.save()
        _restore_form_versions(
            organization=organization,
            version=version,
            locked_forms=locked_forms,
        )
        _restore_view_versions(
            organization=organization,
            version=version,
            locked_views=locked_views,
        )
        application.status = Application.Status.PUBLISHED
        application.active_version = version
        application.full_clean()
        application.save()
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="application",
            target_id=application.id,
            event="application.rollback",
            before=before,
            after={
                "status": application.status,
                "activeVersionId": str(version.id),
                "sequence": version.sequence,
                "draftRevision": application.draft_revision,
                "checksum": version.checksum,
            },
        )
        return application, version


def _restore_form_versions(
    *,
    organization: Organization,
    version: ApplicationVersion,
    locked_forms: list[Form],
) -> None:
    manifest = version.manifest if isinstance(version.manifest, dict) else {}
    entries = manifest.get("formVersions")
    if not isinstance(entries, list):
        raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
    targets: dict[UUID, UUID] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
        try:
            form_id = UUID(str(entry["formId"]))
            version_id = UUID(str(entry["versionId"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE}) from exc
        targets[form_id] = version_id
    forms_by_id = {form.id: form for form in locked_forms}
    for form_id, version_id in targets.items():
        form = forms_by_id.get(form_id)
        form_version = FormVersion.objects.filter(
            organization=organization,
            form_id=form_id,
            pk=version_id,
        ).first()
        if form is None or form_version is None:
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
        form.active_version = form_version
        form.full_clean()
        form.save()
    for form in locked_forms:
        if form.id in targets:
            continue
        form.active_version = None
        form.full_clean()
        form.save()


def _restore_view_versions(
    *,
    organization: Organization,
    version: ApplicationVersion,
    locked_views: list[View],
) -> None:
    manifest = version.manifest if isinstance(version.manifest, dict) else {}
    entries = manifest.get("viewVersions")
    if not isinstance(entries, list):
        raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
    targets: dict[UUID, UUID] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
        try:
            view_id = UUID(str(entry["viewId"]))
            version_id = UUID(str(entry["versionId"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE}) from exc
        targets[view_id] = version_id
    views_by_id = {view.id: view for view in locked_views}
    for view_id, version_id in targets.items():
        view = views_by_id.get(view_id)
        view_version = ViewVersion.objects.filter(
            organization=organization,
            view_id=view_id,
            pk=version_id,
        ).first()
        if view is None or view_version is None:
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
        view.active_version = view_version
        view.full_clean()
        view.save()
    for view in locked_views:
        if view.id in targets:
            continue
        view.active_version = None
        view.full_clean()
        view.save()


def _target_entity_versions(
    *,
    organization: Organization,
    version: ApplicationVersion,
    locked_entities: list[Entity],
) -> list[tuple[Entity, EntityVersion]]:
    manifest = version.manifest if isinstance(version.manifest, dict) else {}
    entries = manifest.get("entityVersions")
    if not isinstance(entries, list):
        raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
    entities_by_id = {entity.id: entity for entity in locked_entities}
    resolved: list[tuple[Entity, EntityVersion]] = []
    target_entity_ids: set[UUID] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
        try:
            entity_id = UUID(str(entry["entityId"]))
            version_id = UUID(str(entry["versionId"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE}) from exc
        entity = entities_by_id.get(entity_id)
        entity_version = EntityVersion.objects.filter(
            organization=organization,
            entity_id=entity_id,
            pk=version_id,
        ).first()
        if entity is None or entity_version is None:
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
        resolved.append((entity, entity_version))
        target_entity_ids.add(entity.id)
    for entity in locked_entities:
        if entity.id in target_entity_ids:
            continue
        if EntityRecord.objects.filter(
            organization=organization,
            entity=entity,
            deleted_at__isnull=True,
        ).exists():
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
    return resolved


def _assert_compatible_records(
    *,
    organization: Organization,
    target_versions: list[tuple[Entity, EntityVersion]],
) -> None:
    for entity, entity_version in target_versions:
        current = entity.active_version
        target_fields = _fields_by_id(entity_version.schema)
        current_fields = _fields_by_id(current.schema if current is not None else {})
        records = list(
            EntityRecord.objects.filter(
                organization=organization,
                entity=entity,
                deleted_at__isnull=True,
            )
        )
        for field_id, target in target_fields.items():
            current_field = current_fields.get(field_id)
            if current_field is not None and _incompatible_field_change(current_field, target):
                if any(field_id in (record.data or {}) for record in records):
                    raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
            if target.get("required") and not _is_system(target):
                for record in records:
                    if _is_blank(target, (record.data or {}).get(field_id)):
                        raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
            if target.get("unique"):
                _assert_unique(records, field_id)
            if _choice_type(target):
                allowed = {
                    str(option.get("id"))
                    for option in target.get("options") or []
                    if isinstance(option, dict)
                }
                for record in records:
                    value = (record.data or {}).get(field_id)
                    if value in (None, "", []):
                        continue
                    values = value if isinstance(value, list) else [value]
                    if any(str(item) not in allowed for item in values):
                        raise ValidationError({"application": INCOMPATIBLE_MESSAGE})


def _fields_by_id(schema: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(schema, dict):
        return {}
    fields = schema.get("fields")
    if not isinstance(fields, list):
        return {}
    mapped: dict[str, dict[str, Any]] = {}
    for item in fields:
        if isinstance(item, dict) and item.get("id"):
            mapped[str(item["id"])] = item
    return mapped


def _incompatible_field_change(current: dict[str, Any], target: dict[str, Any]) -> bool:
    return (
        current.get("fieldType") != target.get("fieldType")
        or current.get("configuration") != target.get("configuration")
        or bool(current.get("unique")) != bool(target.get("unique"))
    )


def _is_system(field: dict[str, Any]) -> bool:
    return field.get("fieldType") in {
        "record_id",
        "created_at",
        "updated_at",
        "created_by",
        "updated_by",
        "auto_number",
        "workflow_status",
    }


def _choice_type(field: dict[str, Any]) -> bool:
    return field.get("fieldType") in {"dropdown", "radio", "checkbox_group", "multi_select"}


def _is_blank(field: dict[str, Any], value: Any) -> bool:
    if value is None or value == "":
        return True
    if field.get("fieldType") in {"checkbox_group", "multi_select"} and value == []:
        return True
    return False


def _assert_unique(records: list[EntityRecord], field_id: str) -> None:
    seen: set[str] = set()
    for record in records:
        value = (record.data or {}).get(field_id)
        if value in (None, ""):
            continue
        key = str(value)
        if key in seen:
            raise ValidationError({"application": INCOMPATIBLE_MESSAGE})
        seen.add(key)
