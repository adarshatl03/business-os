"""Published view runtime. Draft view metadata is never used here."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied

from applications.models import Application
from applications.snapshot import validate_application_manifest
from entities.models import EntityField
from policy.authorization import authorize
from policy.field_masks import readable_field_ids
from policy.resolution import AuthorizationTarget
from records.export_records import actor_can_export_records
from tenancy.models import Membership, Organization
from views.definition import collect_view_field_ids, parse_view_definition
from views.models import ViewVersion


def get_runtime_view(
    *,
    organization: Organization,
    membership: Membership,
    application_id: UUID,
    view_id: UUID,
) -> dict[str, Any]:
    application = (
        Application.objects.select_related("active_version")
        .filter(organization=organization, pk=application_id)
        .first()
    )
    if (
        application is None
        or application.status != Application.Status.PUBLISHED
        or application.active_version_id is None
    ):
        raise ValidationError({"view": "View not found."})
    version = application.active_version
    if version is None:
        raise ValidationError({"view": "View not found."})
    manifest = validate_application_manifest(
        version.manifest,
        application_id=application.id,
        application_version_id=version.id,
    )
    view_version_id = None
    for entry in manifest.get("viewVersions") or []:
        if isinstance(entry, dict) and str(entry.get("viewId")) == str(view_id):
            view_version_id = entry.get("versionId")
            break
    if not view_version_id:
        raise ValidationError({"view": "View not found."})
    snapshot = ViewVersion.objects.filter(
        organization=organization,
        pk=view_version_id,
        view_id=view_id,
    ).first()
    if snapshot is None or not isinstance(snapshot.schema, dict):
        raise ValidationError({"view": "View not found."})
    definition = parse_view_definition(snapshot.schema, view_id=view_id)
    entity_id = UUID(str(definition["entityId"]))
    published_entities = {
        str(entry.get("entityId"))
        for entry in manifest.get("entityVersions") or []
        if isinstance(entry, dict)
    }
    if str(entity_id) not in published_entities:
        raise ValidationError({"view": "View not found."})
    current_fields = {
        str(field_id)
        for field_id in EntityField.objects.filter(
            organization=organization,
            entity_id=entity_id,
        )
        .exclude(status=EntityField.Status.ARCHIVED)
        .values_list("id", flat=True)
    }
    field_ids = [UUID(field_id) for field_id in collect_view_field_ids(definition)]
    readable = readable_field_ids(membership=membership, field_ids=field_ids)
    for item in definition["sort"]:
        if item["fieldId"] not in current_fields:
            raise ValidationError({"incompatible": "View is incompatible with the current schema."})
        if item["fieldId"] not in readable:
            raise PermissionDenied("You cannot manage this organization.")
    if definition["filter"] is not None:
        filter_only = {**definition, "columns": [], "sort": []}
        for field_id in collect_view_field_ids(filter_only):
            if field_id not in current_fields:
                raise ValidationError(
                    {"incompatible": "View is incompatible with the current schema."}
                )
            if field_id not in readable:
                raise PermissionDenied("You cannot manage this organization.")
    columns = [
        column
        for column in definition["columns"]
        if column["fieldId"] in readable and column["fieldId"] in current_fields
    ]
    actions = _permitted_actions(
        membership=membership,
        organization=organization,
        entity_id=entity_id,
        actions=definition["actions"],
    )
    return {
        "applicationId": application.id,
        "applicationVersionId": version.id,
        "viewId": view_id,
        "viewVersionId": snapshot.id,
        "entityId": entity_id,
        "name": definition["name"],
        "kind": definition["kind"],
        "columns": columns,
        "sort": definition["sort"],
        "filter": definition["filter"],
        "actions": actions,
        "forms": definition["forms"],
    }


_ACTION_GRANTS = {
    "create": "record.create",
    "edit": "record.update",
    "view": "record.read",
    "delete": "record.delete",
}


def _permitted_actions(
    *,
    membership: Membership,
    organization: Organization,
    entity_id: UUID,
    actions: list[str],
) -> list[str]:
    permitted: list[str] = []
    for action in actions:
        grant = _ACTION_GRANTS.get(action)
        if grant is None:
            continue
        decision = authorize(
            membership=membership,
            action=grant,
            target=AuthorizationTarget(organization_id=organization.id, entity_id=entity_id),
        )
        if decision.allowed:
            permitted.append(action)
    if actor_can_export_records(
        membership=membership,
        organization=organization,
        entity_id=entity_id,
    ):
        permitted.append("export")
    return permitted
