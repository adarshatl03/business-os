from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

MANIFEST_FORMAT_VERSION = 1
REQUIRED_KEYS = (
    "formatVersion",
    "applicationId",
    "applicationVersionId",
    "entityVersions",
    "formVersions",
    "viewVersions",
    "workflowVersions",
    "ruleVersions",
    "navigation",
)
OPTIONAL_KEYS = ("formSelections", "name", "description", "icon")
FORM_SELECTION_ACTIONS = ("create", "edit", "view")
VERSION_LISTS = {
    "entityVersions": ("entityId", "versionId"),
    "formVersions": ("formId", "versionId"),
    "viewVersions": ("viewId", "versionId"),
    "workflowVersions": ("workflowId", "versionId"),
    "ruleVersions": ("ruleId", "versionId"),
}


def canonical_manifest_bytes(manifest: dict[str, Any]) -> bytes:
    return json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")


def manifest_checksum(manifest: dict[str, Any]) -> str:
    digest = hashlib.sha256(canonical_manifest_bytes(manifest)).hexdigest()
    return f"sha256:{digest}"


def _require_uuid(value: Any, field: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise ValidationError({"manifest": f"{field} must be a UUID."}) from exc


def empty_manifest(*, application_id: UUID, application_version_id: UUID) -> dict[str, Any]:
    return {
        "formatVersion": MANIFEST_FORMAT_VERSION,
        "applicationId": str(application_id),
        "applicationVersionId": str(application_version_id),
        "entityVersions": [],
        "formVersions": [],
        "formSelections": [],
        "viewVersions": [],
        "workflowVersions": [],
        "ruleVersions": [],
        "navigation": [],
    }


def validate_application_manifest(
    manifest: Any,
    *,
    application_id: UUID | None = None,
    application_version_id: UUID | None = None,
) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        raise ValidationError({"manifest": "Manifest must be an object."})
    unknown = sorted(set(manifest) - set(REQUIRED_KEYS) - set(OPTIONAL_KEYS))
    if unknown:
        raise ValidationError({"manifest": "Manifest contains unsupported keys."})
    missing = [key for key in REQUIRED_KEYS if key not in manifest]
    if missing:
        raise ValidationError({"manifest": "Manifest is missing required keys."})
    if manifest["formatVersion"] != MANIFEST_FORMAT_VERSION:
        raise ValidationError({"manifest": "Unsupported manifest format version."})
    resolved_application_id = _require_uuid(manifest["applicationId"], "applicationId")
    resolved_version_id = _require_uuid(
        manifest["applicationVersionId"],
        "applicationVersionId",
    )
    if application_id is not None and resolved_application_id != application_id:
        raise ValidationError({"manifest": "Manifest application ID does not match."})
    if application_version_id is not None and resolved_version_id != application_version_id:
        raise ValidationError({"manifest": "Manifest version ID does not match."})
    for key, fields in VERSION_LISTS.items():
        entries = manifest[key]
        if not isinstance(entries, list):
            raise ValidationError({"manifest": f"{key} must be a list."})
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) != set(fields):
                raise ValidationError({"manifest": f"{key} entries are invalid."})
            for field in fields:
                _require_uuid(entry[field], f"{key}.{field}")
    navigation = manifest["navigation"]
    if not isinstance(navigation, list):
        raise ValidationError({"manifest": "navigation must be a list."})
    seen_orders: set[int] = set()
    for entry in navigation:
        allowed = {"label", "order", "viewId", "entityId"}
        if not isinstance(entry, dict) or not {"label", "order"} <= set(entry) <= allowed:
            raise ValidationError({"manifest": "navigation entries are invalid."})
        label = entry["label"]
        if not isinstance(label, str) or not label.strip():
            raise ValidationError({"manifest": "navigation label is required."})
        if "viewId" in entry:
            _require_uuid(entry["viewId"], "navigation.viewId")
        if "entityId" in entry:
            _require_uuid(entry["entityId"], "navigation.entityId")
        order = entry["order"]
        if not isinstance(order, int) or order < 0:
            raise ValidationError({"manifest": "navigation order must be a non-negative integer."})
        if order in seen_orders:
            raise ValidationError({"manifest": "navigation order must be unique."})
        seen_orders.add(order)
    if "formSelections" in manifest:
        _validate_form_selections(manifest["formSelections"])
    if "name" in manifest:
        name = manifest["name"]
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
            raise ValidationError({"manifest": "Manifest name is invalid."})
    if "description" in manifest and not isinstance(manifest["description"], str):
        raise ValidationError({"manifest": "Manifest description is invalid."})
    if "icon" in manifest:
        icon = manifest["icon"]
        if not isinstance(icon, str) or len(icon) > 64:
            raise ValidationError({"manifest": "Manifest icon is invalid."})
    return manifest


def _validate_form_selections(entries: Any) -> None:
    if not isinstance(entries, list):
        raise ValidationError({"manifest": "formSelections must be a list."})
    seen_entities: set[UUID] = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"entityId", "actions", "views"}:
            raise ValidationError({"manifest": "formSelections entries are invalid."})
        entity_id = _require_uuid(entry["entityId"], "formSelections.entityId")
        if entity_id in seen_entities:
            raise ValidationError({"manifest": "formSelections entity IDs must be unique."})
        seen_entities.add(entity_id)
        actions = entry["actions"]
        if not isinstance(actions, dict) or set(actions) != set(FORM_SELECTION_ACTIONS):
            raise ValidationError({"manifest": "formSelections actions are invalid."})
        for mode in FORM_SELECTION_ACTIONS:
            value = actions[mode]
            if value is not None:
                _require_uuid(value, f"formSelections.actions.{mode}")
        views = entry["views"]
        if not isinstance(views, list):
            raise ValidationError({"manifest": "formSelections views must be a list."})
        seen_views: set[UUID] = set()
        for view in views:
            if not isinstance(view, dict) or set(view) != {"viewId", "formId"}:
                raise ValidationError({"manifest": "formSelections view bindings are invalid."})
            view_id = _require_uuid(view["viewId"], "formSelections.views.viewId")
            _require_uuid(view["formId"], "formSelections.views.formId")
            if view_id in seen_views:
                raise ValidationError({"manifest": "formSelections view IDs must be unique."})
            seen_views.add(view_id)
