from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from applications.exceptions import DependencyExists, DraftRevisionConflict
from applications.models import Application, NavigationItem
from audit.services import append_audit_event
from entities.models import Entity, EntityField
from forms.models import Form
from identity.models import User
from tenancy.exceptions import UniqueConflict
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization
from tenancy.slugs import SLUG_MAX_LENGTH, normalize_slug
from views.models import View


def _alias_from_name(name: str) -> str:
    raw = "".join(
        ch.lower() if ("a" <= ch.lower() <= "z" or "0" <= ch <= "9") else "-" for ch in name.strip()
    )
    collapsed = "-".join(part for part in raw.split("-") if part)
    truncated = collapsed[:SLUG_MAX_LENGTH].rstrip("-")
    return normalize_slug(truncated or "entity")


def _lock_application(
    *,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int | None = None,
) -> Application:
    application = (
        Application.objects.select_for_update()
        .filter(organization=organization, pk=application_id)
        .first()
    )
    if application is None:
        raise ValidationError({"application": "Application not found."})
    if (
        expected_draft_revision is not None
        and application.draft_revision != expected_draft_revision
    ):
        raise DraftRevisionConflict()
    return application


def _get_application(*, organization: Organization, application_id: UUID) -> Application:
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
    for_update: bool = False,
) -> Entity:
    queryset = Entity.objects.filter(
        organization=organization,
        application=application,
        pk=entity_id,
        status=Entity.Status.ACTIVE,
    )
    if for_update:
        queryset = queryset.select_for_update()
    entity = queryset.first()
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    return entity


def require_active_application_entity(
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
        raise ValidationError({"targetEntityId": "Entity not found."})
    return entity


def list_application_entities(
    *,
    organization: Organization,
    application_id: UUID,
) -> tuple[Application, list[Entity]]:
    application = _get_application(organization=organization, application_id=application_id)
    entities = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).order_by("name", "id")
    )
    return application, entities


def get_application_entity(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
) -> tuple[Application, Entity]:
    application = _get_application(organization=organization, application_id=application_id)
    entity = _active_entity(
        organization=organization,
        application=application,
        entity_id=entity_id,
    )
    return application, entity


def attach_entity(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
    name: str,
    alias: str | None = None,
) -> tuple[Application, Entity]:
    require_organization_action(organization, "applications")
    resolved_alias = normalize_slug(alias) if alias else _alias_from_name(name)
    try:
        with transaction.atomic():
            application = _lock_application(
                organization=organization,
                application_id=application_id,
                expected_draft_revision=expected_draft_revision,
            )
            if Entity.objects.filter(application=application, alias=resolved_alias).exists():
                raise UniqueConflict("An entity with this alias already exists.")
            entity = Entity(
                organization=organization,
                application=application,
                name=name,
                alias=resolved_alias,
            )
            entity.full_clean()
            entity.save()
            application.draft_revision += 1
            application.save(update_fields=["draft_revision", "updated_at"])
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="entity",
                target_id=entity.id,
                event="application.entity.attach",
                after={
                    "applicationId": str(application.id),
                    "name": entity.name,
                    "alias": entity.alias,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("An entity with this alias already exists.") from exc
    return application, entity


def update_application_entity(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    expected_draft_revision: int,
    name: str,
) -> tuple[Application, Entity]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        entity = _active_entity(
            organization=organization,
            application=application,
            entity_id=entity_id,
            for_update=True,
        )
        before = {"name": entity.name, "draftRevision": entity.draft_revision}
        entity.name = name
        entity.draft_revision += 1
        entity.full_clean()
        entity.save()
        application.draft_revision += 1
        application.save(update_fields=["draft_revision", "updated_at"])
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity",
            target_id=entity.id,
            event="application.entity.update",
            before=before,
            after={
                "name": entity.name,
                "draftRevision": entity.draft_revision,
                "applicationDraftRevision": application.draft_revision,
            },
        )
    return application, entity


def entity_dependencies(
    *,
    organization: Organization,
    application: Application,
    entity: Entity,
) -> dict:
    navigation_items = list(
        NavigationItem.objects.filter(
            organization=organization,
            application=application,
            target_entity_id=entity.id,
        ).order_by("sort_order", "id")
    )
    fields = list(
        EntityField.objects.filter(
            organization=organization,
            entity=entity,
        )
        .exclude(status=EntityField.Status.ARCHIVED)
        .order_by("alias", "id")
    )
    return {
        "entityId": entity.id,
        "applicationId": application.id,
        "navigationItems": [
            {"id": item.id, "label": item.label, "sortOrder": item.sort_order}
            for item in navigation_items
        ],
        "fields": [
            {"id": field.id, "alias": field.alias, "status": field.status} for field in fields
        ],
        "forms": [
            {"id": form.id, "alias": form.alias, "status": form.status}
            for form in Form.objects.filter(
                organization=organization,
                entity=entity,
            ).order_by("alias", "id")
        ],
        "views": [
            {"id": view.id, "alias": view.alias, "status": view.status}
            for view in View.objects.filter(
                organization=organization,
                entity=entity,
            ).order_by("alias", "id")
        ],
        "workflows": [],
        "canDetach": not navigation_items,
    }


def get_entity_dependencies(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
) -> tuple[Application, Entity, dict]:
    application, entity = get_application_entity(
        organization=organization,
        application_id=application_id,
        entity_id=entity_id,
    )
    return (
        application,
        entity,
        entity_dependencies(
            organization=organization,
            application=application,
            entity=entity,
        ),
    )


def detach_entity(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    expected_draft_revision: int,
) -> Application:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        entity = _active_entity(
            organization=organization,
            application=application,
            entity_id=entity_id,
            for_update=True,
        )
        dependencies = entity_dependencies(
            organization=organization,
            application=application,
            entity=entity,
        )
        if not dependencies["canDetach"]:
            raise DependencyExists()
        entity.status = Entity.Status.ARCHIVED
        entity.full_clean()
        entity.save(update_fields=["status", "updated_at"])
        application.draft_revision += 1
        application.save(update_fields=["draft_revision", "updated_at"])
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity",
            target_id=entity.id,
            event="application.entity.detach",
            before={"name": entity.name, "alias": entity.alias, "status": "active"},
            after={
                "status": entity.status,
                "draftRevision": application.draft_revision,
            },
        )
    return application
