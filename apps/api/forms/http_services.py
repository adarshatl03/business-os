"""HTTP-facing form draft helpers with application and entity lock order."""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from applications.exceptions import DraftRevisionConflict
from applications.models import Application
from audit.services import append_audit_event
from entities.models import Entity
from forms.layout import parse_form_definition
from forms.models import Form
from forms.selection import (
    default_selection_for_form,
    is_empty_form_selection,
    parse_form_selection,
    validate_form_selection,
)
from forms.services import create_form, replace_form_draft
from identity.models import User
from tenancy.exceptions import UniqueConflict
from tenancy.models import Organization
from tenancy.slugs import normalize_slug


def _form_alias(name: str, alias: str | None) -> str:
    if alias:
        return normalize_slug(alias)
    generated = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not generated:
        raise ValidationError({"alias": "Enter a form alias."})
    try:
        return normalize_slug(generated)
    except ValidationError as exc:
        raise ValidationError(
            {"alias": "Use lowercase letters, numbers and single hyphens."}
        ) from exc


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


def _application(*, organization: Organization, application_id: UUID) -> Application:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    return application


def _bump_drafts(*, application: Application, entity: Entity) -> None:
    application.draft_revision += 1
    entity.draft_revision += 1
    application.save(update_fields=["draft_revision", "updated_at"])
    entity.save(update_fields=["draft_revision", "updated_at"])


def list_entity_forms(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
) -> tuple[Application, Entity, list[Form]]:
    application = _application(organization=organization, application_id=application_id)
    entity = _active_entity(
        organization=organization,
        application=application,
        entity_id=entity_id,
    )
    forms = list(
        Form.objects.filter(
            organization=organization,
            application=application,
            entity=entity,
            status=Form.Status.ACTIVE,
        ).order_by("alias", "id")
    )
    return application, entity, forms


def get_entity_form(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    form_id: UUID,
) -> tuple[Application, Entity, Form]:
    application, entity, _forms = list_entity_forms(
        organization=organization,
        application_id=application_id,
        entity_id=entity_id,
    )
    form = Form.objects.filter(
        organization=organization,
        application=application,
        entity=entity,
        pk=form_id,
        status=Form.Status.ACTIVE,
    ).first()
    if form is None:
        raise ValidationError({"form": "Form not found."})
    return application, entity, form


def create_entity_form(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    expected_draft_revision: int,
    name: str,
    alias: str | None,
) -> tuple[Application, Entity, Form]:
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
            resolved_alias = _form_alias(name, alias)
            if Form.objects.filter(entity=entity, alias=resolved_alias).exists():
                raise UniqueConflict("A form with this alias already exists.")
            form = create_form(
                organization=organization,
                entity=entity,
                name=name,
                alias=resolved_alias,
                definition={
                    "formatVersion": 1,
                    "name": name.strip(),
                    "modes": ["create", "edit", "view"],
                    "layout": [],
                },
            )
            current_selection = parse_form_selection(entity.draft_form_selection)
            if is_empty_form_selection(current_selection):
                definition = parse_form_definition(
                    form.draft_definition,
                    form_id=form.id,
                    entity_id=entity.id,
                )
                entity.draft_form_selection = default_selection_for_form(
                    form_id=form.id,
                    modes=list(definition["modes"]),
                )
                entity.save(update_fields=["draft_form_selection", "updated_at"])
            _bump_drafts(application=application, entity=entity)
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="form",
                target_id=form.id,
                event="application.entity.form.create",
                after={
                    "entityId": str(entity.id),
                    "alias": form.alias,
                    "draftRevision": application.draft_revision,
                },
            )
            return application, entity, form
    except IntegrityError as exc:
        raise UniqueConflict("A form with this alias already exists.") from exc


def update_entity_form_draft(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    form_id: UUID,
    expected_draft_revision: int,
    definition: dict[str, Any],
) -> tuple[Application, Entity, Form]:
    with transaction.atomic():
        application = (
            Application.objects.select_for_update()
            .filter(organization=organization, pk=application_id)
            .first()
        )
        if application is None:
            raise ValidationError({"application": "Application not found."})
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
        form = (
            Form.objects.select_for_update()
            .filter(
                organization=organization,
                application=application,
                entity=entity,
                pk=form_id,
                status=Form.Status.ACTIVE,
            )
            .first()
        )
        if form is None:
            raise ValidationError({"form": "Form not found."})
        if form.draft_revision != expected_draft_revision:
            raise DraftRevisionConflict()
        form = replace_form_draft(
            organization=organization,
            form_id=form.id,
            definition=definition,
            expected_draft_revision=expected_draft_revision,
        )
        _bump_drafts(application=application, entity=entity)
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="form",
            target_id=form.id,
            event="application.entity.form.draft.update",
            after={
                "entityId": str(entity.id),
                "formDraftRevision": form.draft_revision,
                "draftRevision": application.draft_revision,
            },
        )
        return application, entity, form


def get_entity_form_selection(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
) -> tuple[Application, Entity, dict[str, Any]]:
    application, entity, _forms = list_entity_forms(
        organization=organization,
        application_id=application_id,
        entity_id=entity_id,
    )
    return application, entity, parse_form_selection(entity.draft_form_selection)


def update_entity_form_selection(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    expected_draft_revision: int,
    selection: dict[str, Any],
) -> tuple[Application, Entity, dict[str, Any]]:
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
        parsed = validate_form_selection(
            selection,
            organization=organization,
            entity_id=entity.id,
        )
        entity.draft_form_selection = parsed
        entity.full_clean()
        entity.save(update_fields=["draft_form_selection", "updated_at"])
        _bump_drafts(application=application, entity=entity)
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity",
            target_id=entity.id,
            event="application.entity.form.selection.update",
            after={
                "entityId": str(entity.id),
                "draftRevision": application.draft_revision,
            },
        )
        return application, entity, parsed
