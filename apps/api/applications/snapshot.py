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
    unknown = sorted(set(manifest) - set(REQUIRED_KEYS))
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
    return manifest
