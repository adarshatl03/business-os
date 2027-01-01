"""Scan field ID references across current metadata and lookup links."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.models import Entity, EntityField
from forms.models import Form, FormVersion
from policy.models import FieldPermission
from records.models import RecordLink, SavedFilter
from tenancy.models import Organization
from views.definition import collect_view_field_ids, parse_view_definition
from views.models import View, ViewVersion

EMPTY_SURFACES = ("workflows", "templates")
BLOCKING_SURFACES = ("rules", "lookupLinks", "savedFilters", "forms", "views", *EMPTY_SURFACES)


def scan_field_dependencies(
    *,
    organization: Organization,
    entity: Entity,
    field: EntityField,
) -> dict[str, Any]:
    field_id = str(field.id)
    rules = _rule_dependents(
        organization=organization,
        entity=entity,
        field_id=field_id,
    )
    permissions = [
        {
            "id": str(row.id),
            "roleKey": row.role.key,
            "access": row.access,
        }
        for row in FieldPermission.objects.filter(
            organization=organization,
            field_id=field.id,
        )
        .select_related("role")
        .order_by("role__key", "id")
    ]
    lookup_links = [
        {"id": str(link.id)}
        for link in RecordLink.objects.filter(
            organization=organization,
            source_field=field,
        ).order_by("id")[:100]
    ]
    saved_filters = [
        {"id": str(item.id)}
        for item in SavedFilter.objects.filter(
            organization=organization,
            entity=entity,
        ).order_by("id")
        if field_id in _collect_field_ids(item.query)
    ]
    forms = _form_dependents(
        organization=organization,
        entity=entity,
        field_id=field_id,
    )
    views = _view_dependents(
        organization=organization,
        entity=entity,
        field_id=field_id,
    )
    payload = {
        "fieldId": field.id,
        "entityId": entity.id,
        "rules": rules,
        "permissions": permissions,
        "lookupLinks": lookup_links,
        "savedFilters": saved_filters,
        "forms": forms,
        "views": views,
        "workflows": [],
        "templates": [],
    }
    payload["referenced"] = any(
        payload[key]
        for key in (
            "rules",
            "permissions",
            "lookupLinks",
            "savedFilters",
            "forms",
            "views",
            *EMPTY_SURFACES,
        )
    )
    payload["canArchive"] = not any(payload[key] for key in BLOCKING_SURFACES)
    return payload


def _form_dependents(
    *,
    organization: Organization,
    entity: Entity,
    field_id: str,
) -> list[dict[str, str]]:
    dependents: list[dict[str, str]] = []
    seen: set[str] = set()
    forms = Form.objects.filter(
        organization=organization,
        entity=entity,
    ).order_by("alias", "id")
    for form in forms:
        referenced = field_id in _collect_field_ids(form.draft_definition)
        if not referenced:
            referenced = any(
                field_id in _collect_field_ids(version.schema)
                for version in FormVersion.objects.filter(
                    organization=organization,
                    form=form,
                )
            )
        if not referenced or str(form.id) in seen:
            continue
        seen.add(str(form.id))
        dependents.append({"id": str(form.id), "alias": form.alias})
    return dependents


def _view_dependents(
    *,
    organization: Organization,
    entity: Entity,
    field_id: str,
) -> list[dict[str, str]]:
    dependents: list[dict[str, str]] = []
    seen: set[str] = set()
    views = View.objects.filter(
        organization=organization,
        entity=entity,
    ).order_by("alias", "id")
    for view in views:
        referenced = field_id in _view_field_ids(view.draft_definition)
        if not referenced:
            referenced = any(
                field_id in _view_field_ids(version.schema)
                for version in ViewVersion.objects.filter(
                    organization=organization,
                    view=view,
                )
            )
        if not referenced or str(view.id) in seen:
            continue
        seen.add(str(view.id))
        dependents.append({"id": str(view.id), "alias": view.alias})
    return dependents


def _view_field_ids(document: Any) -> set[str]:
    try:
        return set(collect_view_field_ids(parse_view_definition(document)))
    except ValidationError:
        return _collect_field_ids(document)


def _rule_dependents(
    *,
    organization: Organization,
    entity: Entity,
    field_id: str,
) -> list[dict[str, str]]:
    dependents: list[dict[str, str]] = []
    fields = EntityField.objects.filter(
        organization=organization,
        entity__application_id=entity.application_id,
    ).exclude(status=EntityField.Status.ARCHIVED)
    for other in fields.order_by("alias", "id"):
        if field_id not in _collect_field_ids(other.validation):
            continue
        if str(other.id) == field_id and _only_self_reference(other.validation, field_id):
            continue
        dependents.append(
            {
                "fieldId": str(other.id),
                "entityId": str(other.entity_id),
                "alias": other.alias,
            }
        )
    return dependents


def _only_self_reference(validation: Any, field_id: str) -> bool:
    referenced = _collect_field_ids(validation)
    return referenced <= {field_id}


def _collect_field_ids(node: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        value = node.get("fieldId")
        if value:
            try:
                found.add(str(UUID(str(value))))
            except TypeError, ValueError:
                pass
        for child in node.values():
            found.update(_collect_field_ids(child))
    elif isinstance(node, list):
        for child in node:
            found.update(_collect_field_ids(child))
    return found
