from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max

from applications.exceptions import DraftRevisionConflict
from applications.models import Application, NavigationItem
from audit.services import append_audit_event
from entities.services import require_active_application_entity
from identity.models import User
from tenancy.exceptions import UniqueConflict
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization

_TEMP_ORDER_BASE = 1_000_000


def list_navigation_items(
    *,
    organization: Organization,
    application_id: UUID,
) -> tuple[Application, list[NavigationItem]]:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    items = list(
        NavigationItem.objects.filter(
            organization=organization,
            application=application,
        ).order_by("sort_order", "id")
    )
    return application, items


def _lock_application(
    *,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
) -> Application:
    application = (
        Application.objects.select_for_update()
        .filter(organization=organization, pk=application_id)
        .first()
    )
    if application is None:
        raise ValidationError({"application": "Application not found."})
    if application.draft_revision != expected_draft_revision:
        raise DraftRevisionConflict()
    return application


def _bump_draft(application: Application) -> None:
    application.draft_revision += 1
    application.save(update_fields=["draft_revision", "updated_at"])


def _next_sort_order(application: Application) -> int:
    current = NavigationItem.objects.filter(application=application).aggregate(Max("sort_order"))[
        "sort_order__max"
    ]
    return 0 if current is None else current + 1


def create_navigation_item(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
    label: str,
    sort_order: int | None = None,
    target_entity_id: UUID | None = None,
    target_view_id: UUID | None = None,
) -> tuple[Application, NavigationItem]:
    require_organization_action(organization, "applications")
    try:
        with transaction.atomic():
            application = _lock_application(
                organization=organization,
                application_id=application_id,
                expected_draft_revision=expected_draft_revision,
            )
            resolved_order = sort_order if sort_order is not None else _next_sort_order(application)
            if NavigationItem.objects.filter(
                application=application,
                sort_order=resolved_order,
            ).exists():
                raise UniqueConflict("A navigation item already uses that order.")
            if target_entity_id is not None:
                require_active_application_entity(
                    organization=organization,
                    application=application,
                    entity_id=target_entity_id,
                )
            item = NavigationItem(
                organization=organization,
                application=application,
                label=label,
                sort_order=resolved_order,
                target_entity_id=target_entity_id,
                target_view_id=target_view_id,
            )
            item.full_clean()
            item.save()
            _bump_draft(application)
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="navigation_item",
                target_id=item.id,
                event="application.navigation.create",
                after={
                    "applicationId": str(application.id),
                    "label": item.label,
                    "sortOrder": item.sort_order,
                    "targetEntityId": str(item.target_entity_id) if item.target_entity_id else None,
                    "targetViewId": str(item.target_view_id) if item.target_view_id else None,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("A navigation item already uses that order.") from exc
    return application, item


def update_navigation_item(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    item_id: UUID,
    expected_draft_revision: int,
    label: str | None = None,
    sort_order: int | None = None,
    target_entity_id: UUID | None = None,
    target_view_id: UUID | None = None,
    clear_entity: bool = False,
    clear_view: bool = False,
) -> tuple[Application, NavigationItem]:
    require_organization_action(organization, "applications")
    try:
        with transaction.atomic():
            application = _lock_application(
                organization=organization,
                application_id=application_id,
                expected_draft_revision=expected_draft_revision,
            )
            item = (
                NavigationItem.objects.select_for_update()
                .filter(
                    organization=organization,
                    application=application,
                    pk=item_id,
                )
                .first()
            )
            if item is None:
                raise ValidationError({"navigation": "Navigation item not found."})
            before = {
                "label": item.label,
                "sortOrder": item.sort_order,
                "targetEntityId": str(item.target_entity_id) if item.target_entity_id else None,
                "targetViewId": str(item.target_view_id) if item.target_view_id else None,
            }
            if label is not None:
                item.label = label
            if sort_order is not None and sort_order != item.sort_order:
                if (
                    NavigationItem.objects.filter(
                        application=application,
                        sort_order=sort_order,
                    )
                    .exclude(pk=item.id)
                    .exists()
                ):
                    raise UniqueConflict("A navigation item already uses that order.")
                item.sort_order = sort_order
            if clear_entity:
                item.target_entity_id = None
            elif target_entity_id is not None:
                require_active_application_entity(
                    organization=organization,
                    application=application,
                    entity_id=target_entity_id,
                )
                item.target_entity_id = target_entity_id
            if clear_view:
                item.target_view_id = None
            elif target_view_id is not None:
                item.target_view_id = target_view_id
            item.full_clean()
            item.save()
            _bump_draft(application)
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="navigation_item",
                target_id=item.id,
                event="application.navigation.update",
                before=before,
                after={
                    "label": item.label,
                    "sortOrder": item.sort_order,
                    "targetEntityId": str(item.target_entity_id) if item.target_entity_id else None,
                    "targetViewId": str(item.target_view_id) if item.target_view_id else None,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("A navigation item already uses that order.") from exc
    return application, item


def delete_navigation_item(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    item_id: UUID,
    expected_draft_revision: int,
) -> Application:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        item = (
            NavigationItem.objects.select_for_update()
            .filter(
                organization=organization,
                application=application,
                pk=item_id,
            )
            .first()
        )
        if item is None:
            raise ValidationError({"navigation": "Navigation item not found."})
        before = {
            "label": item.label,
            "sortOrder": item.sort_order,
            "targetEntityId": str(item.target_entity_id) if item.target_entity_id else None,
            "targetViewId": str(item.target_view_id) if item.target_view_id else None,
        }
        item_id_value = item.id
        item.delete()
        _bump_draft(application)
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="navigation_item",
            target_id=item_id_value,
            event="application.navigation.delete",
            before=before,
            after={"draftRevision": application.draft_revision},
        )
    return application


def reorder_navigation_items(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
    item_ids: list[UUID],
) -> tuple[Application, list[NavigationItem]]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        items = list(
            NavigationItem.objects.select_for_update()
            .filter(organization=organization, application=application)
            .order_by("sort_order", "id")
        )
        current_ids = {item.id for item in items}
        if len(item_ids) != len(current_ids) or set(item_ids) != current_ids:
            raise ValidationError(
                {"itemIds": "Provide every navigation item exactly once in the new order."}
            )
        by_id = {item.id: item for item in items}
        for index, item in enumerate(items):
            item.sort_order = _TEMP_ORDER_BASE + index
            item.save(update_fields=["sort_order", "updated_at"])
        for index, item_id in enumerate(item_ids):
            item = by_id[item_id]
            item.sort_order = index
            item.save(update_fields=["sort_order", "updated_at"])
        _bump_draft(application)
        ordered = [by_id[item_id] for item_id in item_ids]
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="application",
            target_id=application.id,
            event="application.navigation.reorder",
            after={
                "itemIds": [str(item_id) for item_id in item_ids],
                "draftRevision": application.draft_revision,
            },
        )
    return application, ordered
