"""Published view runtime. Draft view metadata is never used here."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied

from applications.models import Application
from applications.snapshot import validate_application_manifest
from policy.field_masks import readable_field_ids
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
    field_ids = [UUID(field_id) for field_id in collect_view_field_ids(definition)]
    readable = readable_field_ids(membership=membership, field_ids=field_ids)
    for item in definition["sort"]:
        if item["fieldId"] not in readable:
            raise PermissionDenied("You cannot manage this organization.")
    if definition["filter"] is not None:
        filter_only = {**definition, "columns": [], "sort": []}
        for field_id in collect_view_field_ids(filter_only):
            if field_id not in readable:
                raise PermissionDenied("You cannot manage this organization.")
    columns = [column for column in definition["columns"] if column["fieldId"] in readable]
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
        "actions": definition["actions"],
        "forms": definition["forms"],
    }
