"""Library helpers for view drafts and immutable view versions."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from entities.models import Entity
from identity.models import User
from tenancy.models import Organization
from views.models import View, ViewVersion
from views.schema import validate_view_definition, view_checksum


def empty_view_definition(*, view_id: UUID, entity_id: UUID, name: str, field_id: UUID) -> dict:
    return {
        "formatVersion": 1,
        "viewId": str(view_id),
        "entityId": str(entity_id),
        "name": name,
        "kind": "grid",
        "columns": [{"fieldId": str(field_id), "label": ""}],
        "sort": [],
        "filter": None,
        "actions": ["create", "edit", "view"],
        "forms": {"create": None, "edit": None, "view": None},
    }


def create_view(
    *,
    organization: Organization,
    entity: Entity,
    name: str,
    alias: str,
    definition: dict[str, Any],
) -> View:
    view = View(
        organization=organization,
        application=entity.application,
        entity=entity,
        name=name,
        alias=alias,
    )
    stamped = dict(definition)
    stamped.setdefault("viewId", str(view.id))
    stamped.setdefault("entityId", str(entity.id))
    view.draft_definition = stamped
    view.full_clean()
    view.save()
    return view


def replace_view_draft(
    *,
    organization: Organization,
    view_id: UUID,
    definition: dict[str, Any],
    expected_draft_revision: int,
) -> View:
    with transaction.atomic():
        view = (
            View.objects.select_for_update()
            .select_related("entity")
            .filter(organization=organization, pk=view_id, status=View.Status.ACTIVE)
            .first()
        )
        if view is None:
            raise ValidationError({"view": "View not found."})
        if view.draft_revision != expected_draft_revision:
            raise ValidationError({"draftRevision": "Draft revision conflict."})
        view.draft_definition = validate_view_definition(
            definition,
            organization=organization,
            entity=view.entity,
            view_id=view.id,
        )
        view.name = str(view.draft_definition["name"])
        view.draft_revision += 1
        view.save()
        return view


def freeze_view_version(
    *,
    actor: User | None,
    organization: Organization,
    view: View,
) -> ViewVersion:
    definition = validate_view_definition(
        view.draft_definition,
        organization=organization,
        entity=view.entity,
        view_id=view.id,
    )
    next_sequence = (
        ViewVersion.objects.filter(organization=organization, view=view).aggregate(Max("sequence"))[
            "sequence__max"
        ]
        or 0
    ) + 1
    version = ViewVersion(
        organization=organization,
        view=view,
        sequence=next_sequence,
        schema=definition,
        checksum=view_checksum(definition),
        published_by=actor,
        published_at=timezone.now(),
    )
    version.save()
    view.active_version = version
    view.save()
    return version
