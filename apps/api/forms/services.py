"""Library helpers for form drafts and immutable form versions."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from entities.models import Entity
from forms.models import Form, FormVersion
from forms.schema import form_checksum, validate_form_definition
from identity.models import User
from tenancy.models import Organization


def create_form(
    *,
    organization: Organization,
    entity: Entity,
    name: str,
    alias: str,
    definition: dict[str, Any],
) -> Form:
    form = Form(
        organization=organization,
        application=entity.application,
        entity=entity,
        name=name,
        alias=alias,
    )
    stamped = dict(definition)
    stamped.setdefault("formId", str(form.id))
    stamped.setdefault("entityId", str(entity.id))
    form.draft_definition = stamped
    form.full_clean()
    form.save()
    return form


def replace_form_draft(
    *,
    organization: Organization,
    form_id: UUID,
    definition: dict[str, Any],
    expected_draft_revision: int,
) -> Form:
    with transaction.atomic():
        form = (
            Form.objects.select_for_update()
            .select_related("entity")
            .filter(organization=organization, pk=form_id, status=Form.Status.ACTIVE)
            .first()
        )
        if form is None:
            raise ValidationError({"form": "Form not found."})
        if form.draft_revision != expected_draft_revision:
            raise ValidationError({"draftRevision": "Draft revision conflict."})
        form.draft_definition = validate_form_definition(
            definition,
            organization=organization,
            entity=form.entity,
            form_id=form.id,
        )
        form.name = str(form.draft_definition["name"])
        form.draft_revision += 1
        form.save()
        return form


def freeze_form_version(
    *,
    actor: User | None,
    organization: Organization,
    form: Form,
) -> FormVersion:
    definition = validate_form_definition(
        form.draft_definition,
        organization=organization,
        entity=form.entity,
        form_id=form.id,
    )
    next_sequence = (
        FormVersion.objects.filter(organization=organization, form=form).aggregate(Max("sequence"))[
            "sequence__max"
        ]
        or 0
    ) + 1
    version = FormVersion(
        organization=organization,
        form=form,
        sequence=next_sequence,
        schema=definition,
        checksum=form_checksum(definition),
        published_by=actor,
        published_at=timezone.now(),
    )
    version.save()
    form.active_version = version
    form.save()
    return version
