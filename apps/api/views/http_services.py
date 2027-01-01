"""HTTP-facing view draft helpers with application and entity lock order."""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from applications.exceptions import DraftRevisionConflict
from applications.models import Application
from audit.services import append_audit_event
from entities.models import Entity, EntityField, EntityFieldOption
from forms.models import Form
from identity.models import User
from tenancy.exceptions import UniqueConflict
from tenancy.models import Organization
from tenancy.slugs import normalize_slug
from views.models import View
from views.schema import validate_view_definition
from views.services import create_view, empty_view_definition, replace_view_draft

PREVIEW_ROW_IDS = (
    UUID("00000000-0000-4000-8000-000000000001"),
    UUID("00000000-0000-4000-8000-000000000002"),
)


def _view_alias(name: str, alias: str | None) -> str:
    if alias:
        return normalize_slug(alias)
    generated = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not generated:
        raise ValidationError({"alias": "Enter a view alias."})
    try:
        return normalize_slug(generated)
    except ValidationError as exc:
        raise ValidationError(
            {"alias": "Use lowercase letters, numbers and single hyphens."}
        ) from exc


def _application(*, organization: Organization, application_id: UUID) -> Application:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    return application


def _active_entity(
    *,
    organization: Organization,
    application: Application,
    entity_id: UUID,
) -> Entity:
    entity = Entity.objects.filter(
        organization=organization,
        application=application,
        pk=entity_id,
        status=Entity.Status.ACTIVE,
    ).first()
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    return entity


def _bump_drafts(*, application: Application, entity: Entity) -> None:
    application.draft_revision += 1
    entity.draft_revision += 1
    application.save(update_fields=["draft_revision", "updated_at"])
    entity.save(update_fields=["draft_revision", "updated_at"])


def _first_active_field(*, organization: Organization, entity: Entity) -> EntityField:
    field = (
        EntityField.objects.filter(organization=organization, entity=entity)
        .exclude(status=EntityField.Status.ARCHIVED)
        .order_by("sort_order", "id")
        .first()
    )
    if field is None:
        raise ValidationError({"columns": "Create a field before adding a view."})
    return field


def list_entity_views(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
) -> tuple[Application, Entity, list[View]]:
    application = _application(organization=organization, application_id=application_id)
    entity = _active_entity(
        organization=organization,
        application=application,
        entity_id=entity_id,
    )
    views = list(
        View.objects.filter(
            organization=organization,
            application=application,
            entity=entity,
            status=View.Status.ACTIVE,
        ).order_by("alias", "id")
    )
    return application, entity, views


def get_entity_view(
    *,
    organization: Organization,
    application_id: UUID,
    view_id: UUID,
) -> tuple[Application, Entity, View]:
    application = _application(organization=organization, application_id=application_id)
    view = (
        View.objects.select_related("entity")
        .filter(
            organization=organization,
            application=application,
            pk=view_id,
            status=View.Status.ACTIVE,
        )
        .first()
    )
    if view is None or view.entity.status != Entity.Status.ACTIVE:
        raise ValidationError({"view": "View not found."})
    return application, view.entity, view


def create_entity_view(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    expected_draft_revision: int,
    name: str,
    alias: str | None,
) -> tuple[Application, Entity, View]:
    try:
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
            entity = (
                Entity.objects.select_for_update()
                .filter(
                    organization=organization,
                    application=application,
                    pk=entity_id,
                    status=Entity.Status.ACTIVE,
                )
                .first()
            )
            if entity is None:
                raise ValidationError({"entity": "Entity not found."})
            field = _first_active_field(organization=organization, entity=entity)
            resolved_alias = _view_alias(name, alias)
            if View.objects.filter(entity=entity, alias=resolved_alias).exists():
                raise UniqueConflict("A view with this alias already exists.")
            definition = empty_view_definition(
                view_id=entity.id,
                entity_id=entity.id,
                name=name.strip(),
                field_id=field.id,
            )
            view = create_view(
                organization=organization,
                entity=entity,
                name=name,
                alias=resolved_alias,
                definition=definition,
            )
            _bump_drafts(application=application, entity=entity)
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="view",
                target_id=view.id,
                event="application.entity.view.create",
                after={
                    "entityId": str(entity.id),
                    "alias": view.alias,
                    "draftRevision": application.draft_revision,
                },
            )
            return application, entity, view
    except IntegrityError as exc:
        raise UniqueConflict("A view with this alias already exists.") from exc


def update_entity_view_draft(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    view_id: UUID,
    expected_draft_revision: int,
    definition: dict[str, Any],
) -> tuple[Application, Entity, View]:
    with transaction.atomic():
        application = (
            Application.objects.select_for_update()
            .filter(organization=organization, pk=application_id)
            .first()
        )
        if application is None:
            raise ValidationError({"application": "Application not found."})
        view = (
            View.objects.select_for_update()
            .select_related("entity")
            .filter(
                organization=organization,
                application=application,
                pk=view_id,
                status=View.Status.ACTIVE,
            )
            .first()
        )
        if view is None:
            raise ValidationError({"view": "View not found."})
        entity = (
            Entity.objects.select_for_update()
            .filter(
                organization=organization,
                application=application,
                pk=view.entity_id,
                status=Entity.Status.ACTIVE,
            )
            .first()
        )
        if entity is None:
            raise ValidationError({"entity": "Entity not found."})
        if view.draft_revision != expected_draft_revision:
            raise DraftRevisionConflict()
        view = replace_view_draft(
            organization=organization,
            view_id=view.id,
            definition=definition,
            expected_draft_revision=expected_draft_revision,
        )
        _bump_drafts(application=application, entity=entity)
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="view",
            target_id=view.id,
            event="application.entity.view.draft.update",
            after={
                "entityId": str(entity.id),
                "viewDraftRevision": view.draft_revision,
                "draftRevision": application.draft_revision,
            },
        )
        return application, entity, view


def get_draft_view_preview(
    *,
    organization: Organization,
    application_id: UUID,
    view_id: UUID,
) -> dict[str, Any]:
    application, entity, view = get_entity_view(
        organization=organization,
        application_id=application_id,
        view_id=view_id,
    )
    try:
        definition = validate_view_definition(
            view.draft_definition,
            organization=organization,
            entity=entity,
            view_id=view.id,
        )
    except ValidationError as exc:
        raise ValidationError(
            {"definition": "View is incompatible with the current schema."}
        ) from exc
    fields = _preview_fields(organization=organization, entity=entity, definition=definition)
    return {
        "applicationId": application.id,
        "applicationDraftRevision": application.draft_revision,
        "viewId": view.id,
        "viewDraftRevision": view.draft_revision,
        "entityId": entity.id,
        "source": "draft",
        "liveRecords": False,
        "definition": definition,
        "fields": fields,
        "rows": _preview_rows(fields),
        "lookups": {},
    }


def _preview_fields(
    *,
    organization: Organization,
    entity: Entity,
    definition: dict[str, Any],
) -> list[dict[str, Any]]:
    wanted = [column["fieldId"] for column in definition["columns"]]
    fields = {
        str(field.id): field
        for field in EntityField.objects.filter(
            organization=organization,
            entity=entity,
            pk__in=wanted,
        ).exclude(status=EntityField.Status.ARCHIVED)
    }
    payload: list[dict[str, Any]] = []
    for field_id in wanted:
        field = fields.get(field_id)
        if field is None:
            raise ValidationError({"definition": "View is incompatible with the current schema."})
        options = [
            {"id": str(option.id), "label": option.label}
            for option in EntityFieldOption.objects.filter(
                organization=organization,
                field=field,
                status=EntityFieldOption.Status.ACTIVE,
            ).order_by("sort_order", "id")
        ]
        payload.append(
            {
                "id": str(field.id),
                "label": field.label,
                "fieldType": field.field_type,
                "configuration": field.configuration,
                "options": options,
            }
        )
    return payload


def _preview_rows(fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, row_id in enumerate(PREVIEW_ROW_IDS):
        rows.append(
            {
                "id": str(row_id),
                "data": {
                    field["id"]: _synthetic_sample_value(field, row_index=index) for field in fields
                },
            }
        )
    return rows


def _synthetic_sample_value(field: dict[str, Any], *, row_index: int) -> Any:
    field_type = field["fieldType"]
    suffix = "" if row_index == 0 else f" {row_index + 1}"
    if field_type in {"text", "multiline"}:
        return f"Sample text{suffix}"
    if field_type == "email":
        return "preview@example.com" if row_index == 0 else "preview2@example.com"
    if field_type == "url":
        return "https://example.com/preview" if row_index == 0 else "https://example.com/preview-2"
    if field_type == "phone":
        return "+15555550100" if row_index == 0 else "+15555550101"
    if field_type == "integer":
        return row_index + 1
    if field_type in {"decimal", "currency", "percentage"}:
        scale = field.get("configuration", {}).get("scale")
        digits = scale if isinstance(scale, int) and scale > 0 else 0
        whole = str(row_index + 1)
        if digits <= 0:
            return whole
        return f"{whole}.{'0' * digits}"
    if field_type == "date":
        return "2026-01-15" if row_index == 0 else "2026-01-16"
    if field_type == "time":
        return "09:00:00" if row_index == 0 else "10:00:00"
    if field_type == "datetime":
        return "2026-01-15T09:00:00Z" if row_index == 0 else "2026-01-16T09:00:00Z"
    if field_type == "boolean":
        return row_index == 1
    if field_type in {"dropdown", "radio"}:
        options = field.get("options") or []
        if not options:
            return None
        chosen = options[min(row_index, len(options) - 1)]
        return chosen["id"]
    if field_type in {"checkbox_group", "multi_select"}:
        options = field.get("options") or []
        return [options[0]["id"]] if options else []
    return None


def list_entity_forms_for_views(
    *,
    organization: Organization,
    entity: Entity,
) -> list[dict[str, str]]:
    return [
        {"id": str(form.id), "name": form.name, "alias": form.alias}
        for form in Form.objects.filter(
            organization=organization,
            entity=entity,
            status=Form.Status.ACTIVE,
        ).order_by("alias", "id")
    ]
