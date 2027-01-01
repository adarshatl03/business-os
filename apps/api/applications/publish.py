"""Atomic application publication. Draft edits never rewrite a published snapshot."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID, uuid4

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from applications.exceptions import DraftInvalid, DraftRevisionConflict, MigrationRequired
from applications.models import Application, ApplicationVersion, NavigationItem
from applications.snapshot import manifest_checksum, validate_application_manifest
from applications.validation import validate_application_draft
from audit.services import append_audit_event
from entities.choice_fields import is_choice_family
from entities.models import Entity, EntityField, EntityFieldOption, EntityVersion
from forms.models import Form
from forms.selection import parse_form_selection
from forms.services import freeze_form_version
from identity.models import User
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization
from views.models import View
from views.services import freeze_view_version


def publish_application(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
    allow_migration: bool = False,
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
        if application.status == Application.Status.ARCHIVED:
            raise ValidationError({"application": "Archived applications cannot be published."})
        if application.draft_revision != expected_draft_revision:
            raise DraftRevisionConflict()
        existing = _published_version_for_revision(
            organization=organization,
            application=application,
            draft_revision=expected_draft_revision,
        )
        if existing is not None:
            return application, existing
        if not allow_migration:
            from applications.schema_compat import (
                BLOCKED,
                MIGRATION_REQUIRED,
                classify_application_schema_changes,
            )

            compatibility = classify_application_schema_changes(
                organization=organization,
                application_id=application.id,
            )
            if compatibility["classification"] in {MIGRATION_REQUIRED, BLOCKED}:
                raise MigrationRequired()
        result = validate_application_draft(
            organization=organization,
            application_id=application.id,
        )
        if not result["valid"]:
            raise DraftInvalid(result["issues"])
        entity_versions = _freeze_entity_versions(
            actor=actor,
            organization=organization,
            application=application,
        )
        form_versions = _freeze_form_versions(
            actor=actor,
            organization=organization,
            application=application,
        )
        view_versions = _freeze_view_versions(
            actor=actor,
            organization=organization,
            application=application,
        )
        version_id = uuid4()
        manifest = validate_application_manifest(
            {
                "formatVersion": 1,
                "applicationId": str(application.id),
                "applicationVersionId": str(version_id),
                "entityVersions": [
                    {"entityId": str(entity_id), "versionId": str(version.id)}
                    for entity_id, version in entity_versions
                ],
                "formVersions": [
                    {"formId": str(form_id), "versionId": str(version.id)}
                    for form_id, version in form_versions
                ],
                "formSelections": _freeze_form_selections(
                    organization=organization,
                    application=application,
                ),
                "viewVersions": [
                    {"viewId": str(view_id), "versionId": str(version.id)}
                    for view_id, version in view_versions
                ],
                "workflowVersions": [],
                "ruleVersions": [],
                "name": application.name,
                "description": application.description,
                "icon": application.icon,
                "navigation": _freeze_navigation(
                    organization=organization,
                    application=application,
                ),
            },
            application_id=application.id,
            application_version_id=version_id,
        )
        next_sequence = (
            ApplicationVersion.objects.filter(
                organization=organization,
                application=application,
            ).aggregate(Max("sequence"))["sequence__max"]
            or 0
        ) + 1
        version = ApplicationVersion(
            id=version_id,
            organization=organization,
            application=application,
            sequence=next_sequence,
            source_draft_revision=application.draft_revision,
            manifest=manifest,
            checksum=manifest_checksum(manifest),
            published_by=actor,
            published_at=timezone.now(),
        )
        version.full_clean()
        version.save()
        before = {
            "status": application.status,
            "activeVersionId": (
                str(application.active_version_id) if application.active_version_id else None
            ),
            "draftRevision": application.draft_revision,
        }
        application.status = Application.Status.PUBLISHED
        application.active_version = version
        application.full_clean()
        application.save()
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="application",
            target_id=application.id,
            event="application.publish",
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


def _published_version_for_revision(
    *,
    organization: Organization,
    application: Application,
    draft_revision: int,
) -> ApplicationVersion | None:
    if application.status != Application.Status.PUBLISHED or application.active_version_id is None:
        return None
    version = ApplicationVersion.objects.filter(
        organization=organization,
        application=application,
        pk=application.active_version_id,
        source_draft_revision=draft_revision,
    ).first()
    return version


def _freeze_entity_versions(
    *,
    actor: User,
    organization: Organization,
    application: Application,
) -> list[tuple[UUID, EntityVersion]]:
    frozen: list[tuple[UUID, EntityVersion]] = []
    entities = list(
        Entity.objects.select_for_update()
        .filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        )
        .order_by("id")
    )
    published_at = timezone.now()
    for entity in entities:
        schema = _entity_schema(organization=organization, entity=entity)
        next_sequence = (
            EntityVersion.objects.filter(organization=organization, entity=entity).aggregate(
                Max("sequence")
            )["sequence__max"]
            or 0
        ) + 1
        version = EntityVersion(
            organization=organization,
            entity=entity,
            sequence=next_sequence,
            schema=schema,
            checksum=_schema_checksum(schema),
            published_by=actor,
            published_at=published_at,
        )
        version.full_clean()
        version.save()
        entity.active_version = version
        entity.full_clean()
        entity.save()
        frozen.append((entity.id, version))
    return frozen


def _freeze_form_versions(
    *,
    actor: User,
    organization: Organization,
    application: Application,
) -> list[tuple[UUID, Any]]:
    frozen: list[tuple[UUID, Any]] = []
    active_entity_ids = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).values_list("id", flat=True)
    )
    forms = list(
        Form.objects.select_for_update()
        .filter(
            organization=organization,
            application=application,
            entity_id__in=active_entity_ids,
            status=Form.Status.ACTIVE,
        )
        .order_by("id")
    )
    for form in forms:
        version = freeze_form_version(
            actor=actor,
            organization=organization,
            form=form,
        )
        frozen.append((form.id, version))
    return frozen


def _freeze_view_versions(
    *,
    actor: User,
    organization: Organization,
    application: Application,
) -> list[tuple[UUID, Any]]:
    frozen: list[tuple[UUID, Any]] = []
    active_entity_ids = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).values_list("id", flat=True)
    )
    views = list(
        View.objects.select_for_update()
        .filter(
            organization=organization,
            application=application,
            entity_id__in=active_entity_ids,
            status=View.Status.ACTIVE,
        )
        .order_by("id")
    )
    for view in views:
        version = freeze_view_version(
            actor=actor,
            organization=organization,
            view=view,
        )
        frozen.append((view.id, version))
    return frozen


def _entity_schema(*, organization: Organization, entity: Entity) -> dict[str, Any]:
    fields = list(
        EntityField.objects.filter(organization=organization, entity=entity)
        .exclude(status=EntityField.Status.ARCHIVED)
        .order_by("sort_order", "id")
    )
    payload_fields: list[dict[str, Any]] = []
    for field in fields:
        item: dict[str, Any] = {
            "id": str(field.id),
            "alias": field.alias,
            "label": field.label,
            "description": field.description,
            "fieldType": field.field_type,
            "required": field.required,
            "unique": field.unique,
            "readOnly": field.read_only,
            "searchable": field.searchable,
            "indexed": field.indexed,
            "default": field.default_value,
            "validation": field.validation or [],
            "configuration": field.configuration or {},
            "status": field.status,
            "sortOrder": field.sort_order,
        }
        if is_choice_family(field.field_type):
            item["options"] = [
                {
                    "id": str(option.id),
                    "label": option.label,
                    "sortOrder": option.sort_order,
                    "status": option.status,
                }
                for option in EntityFieldOption.objects.filter(
                    organization=organization,
                    field=field,
                ).order_by("sort_order", "id")
            ]
        payload_fields.append(item)
    return {
        "formatVersion": 1,
        "entityId": str(entity.id),
        "alias": entity.alias,
        "name": entity.name,
        "fields": payload_fields,
    }


def _freeze_form_selections(
    *,
    organization: Organization,
    application: Application,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    entities = Entity.objects.filter(
        organization=organization,
        application=application,
        status=Entity.Status.ACTIVE,
    ).order_by("id")
    for entity in entities:
        selection = parse_form_selection(entity.draft_form_selection)
        entries.append(
            {
                "entityId": str(entity.id),
                "actions": selection["actions"],
                "views": selection["views"],
            }
        )
    return entries


def _freeze_navigation(
    *,
    organization: Organization,
    application: Application,
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    items = NavigationItem.objects.filter(
        organization=organization,
        application=application,
    ).order_by("sort_order", "id")
    for item in items:
        entry: dict[str, Any] = {"label": item.label, "order": item.sort_order}
        if item.target_entity_id:
            entry["entityId"] = str(item.target_entity_id)
        if item.target_view_id:
            entry["viewId"] = str(item.target_view_id)
        entries.append(entry)
    return entries


def _schema_checksum(schema: dict[str, Any]) -> str:
    encoded = json.dumps(schema, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"
