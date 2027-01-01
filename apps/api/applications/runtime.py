"""Published application runtime. Draft metadata is never used here."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from applications.models import Application, ApplicationVersion
from applications.snapshot import validate_application_manifest
from tenancy.models import Organization
from views.models import ViewVersion


def list_runtime_applications(*, organization: Organization) -> list[dict[str, Any]]:
    applications = (
        Application.objects.filter(
            organization=organization,
            status=Application.Status.PUBLISHED,
            active_version__isnull=False,
        )
        .select_related("active_version")
        .order_by("name", "id")
    )
    payload: list[dict[str, Any]] = []
    for application in applications:
        version = application.active_version
        if version is None:
            continue
        display = _published_display(application=application, version=version)
        payload.append(
            {
                "id": application.id,
                "slug": application.slug,
                "applicationVersionId": version.id,
                **display,
            }
        )
    payload.sort(key=lambda item: (str(item["name"]).lower(), str(item["id"])))
    return payload


def get_runtime_application(
    *,
    organization: Organization,
    application_id: UUID,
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
        raise ValidationError({"application": "Application not found."})
    version = application.active_version
    if version is None:
        raise ValidationError({"application": "Application not found."})
    manifest = validate_application_manifest(
        version.manifest,
        application_id=application.id,
        application_version_id=version.id,
    )
    display = _published_display(application=application, version=version)
    return {
        "applicationId": application.id,
        "applicationVersionId": version.id,
        "slug": application.slug,
        **display,
        "navigation": _runtime_navigation(
            organization=organization,
            manifest=manifest,
        ),
    }


def _published_display(
    *,
    application: Application,
    version: ApplicationVersion,
) -> dict[str, str]:
    manifest = version.manifest if isinstance(version.manifest, dict) else {}
    name = manifest.get("name")
    description = manifest.get("description")
    icon = manifest.get("icon")
    return {
        "name": name.strip() if isinstance(name, str) and name.strip() else application.name,
        "description": description if isinstance(description, str) else application.description,
        "icon": icon if isinstance(icon, str) else application.icon,
    }


def _runtime_navigation(
    *,
    organization: Organization,
    manifest: dict[str, Any],
) -> list[dict[str, Any]]:
    view_versions = {
        str(entry["viewId"]): str(entry["versionId"])
        for entry in manifest.get("viewVersions") or []
        if isinstance(entry, dict) and entry.get("viewId") and entry.get("versionId")
    }
    items: list[dict[str, Any]] = []
    for entry in sorted(manifest.get("navigation") or [], key=lambda item: item["order"]):
        view_id = entry.get("viewId")
        entity_id = entry.get("entityId")
        if view_id and not entity_id:
            version_id = view_versions.get(str(view_id))
            if version_id:
                snapshot = ViewVersion.objects.filter(
                    organization=organization,
                    pk=version_id,
                    view_id=view_id,
                ).first()
                if snapshot is not None and isinstance(snapshot.schema, dict):
                    entity_id = snapshot.schema.get("entityId")
        items.append(
            {
                "label": entry["label"],
                "order": entry["order"],
                "entityId": str(entity_id) if entity_id else None,
                "viewId": str(view_id) if view_id else None,
            }
        )
    return items
