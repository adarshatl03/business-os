"""Format-version-1 form selection for entity actions and later views."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from forms.layout import FORM_MODES, parse_form_definition
from forms.models import Form
from tenancy.models import Organization

SELECTION_FORMAT_VERSION = 1
SELECTION_KEYS = ("formatVersion", "actions", "views")
ACTION_KEYS = FORM_MODES
VIEW_KEYS = ("viewId", "formId")
MAX_VIEW_BINDINGS = 50


def empty_form_selection() -> dict[str, Any]:
    return {
        "formatVersion": SELECTION_FORMAT_VERSION,
        "actions": {mode: None for mode in ACTION_KEYS},
        "views": [],
    }


def _require_uuid(value: Any, field: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ValidationError({field: f"{field} must be a UUID."}) from exc


def parse_form_selection(document: Any) -> dict[str, Any]:
    if document in (None, {}):
        return empty_form_selection()
    if not isinstance(document, dict):
        raise ValidationError({"selection": "Form selection must be an object."})
    unknown = sorted(set(document) - set(SELECTION_KEYS))
    if unknown:
        raise ValidationError({"selection": "Form selection contains unsupported keys."})
    missing = [key for key in SELECTION_KEYS if key not in document]
    if missing:
        raise ValidationError({"selection": "Form selection is missing required keys."})
    if document["formatVersion"] != SELECTION_FORMAT_VERSION:
        raise ValidationError({"formatVersion": "Unsupported form selection format version."})
    actions = document["actions"]
    if not isinstance(actions, dict):
        raise ValidationError({"actions": "Form actions must be an object."})
    unknown_actions = sorted(set(actions) - set(ACTION_KEYS))
    if unknown_actions:
        raise ValidationError({"actions": "Form actions contain unsupported keys."})
    missing_actions = [mode for mode in ACTION_KEYS if mode not in actions]
    if missing_actions:
        raise ValidationError({"actions": "Form actions must include create, edit and view."})
    parsed_actions: dict[str, str | None] = {}
    for mode in ACTION_KEYS:
        value = actions[mode]
        parsed_actions[mode] = None if value is None else _require_uuid(value, f"actions.{mode}")
    views = document["views"]
    if not isinstance(views, list):
        raise ValidationError({"views": "Form view bindings must be a list."})
    if len(views) > MAX_VIEW_BINDINGS:
        raise ValidationError({"views": "Form view bindings exceed the allowed count."})
    parsed_views: list[dict[str, str]] = []
    seen_views: set[str] = set()
    for entry in views:
        if not isinstance(entry, dict) or set(entry) != set(VIEW_KEYS):
            raise ValidationError({"views": "Form view bindings are invalid."})
        view_id = _require_uuid(entry["viewId"], "views.viewId")
        form_id = _require_uuid(entry["formId"], "views.formId")
        if view_id in seen_views:
            raise ValidationError({"views": "Form view bindings must use unique view IDs."})
        seen_views.add(view_id)
        parsed_views.append({"viewId": view_id, "formId": form_id})
    return {
        "formatVersion": SELECTION_FORMAT_VERSION,
        "actions": parsed_actions,
        "views": parsed_views,
    }


def selected_form_ids(selection: dict[str, Any]) -> set[str]:
    ids = {form_id for form_id in selection["actions"].values() if form_id}
    ids.update(entry["formId"] for entry in selection["views"])
    return ids


def is_empty_form_selection(selection: dict[str, Any]) -> bool:
    return not selected_form_ids(selection)


def default_selection_for_form(*, form_id: UUID, modes: list[str]) -> dict[str, Any]:
    selection = empty_form_selection()
    for mode in ACTION_KEYS:
        if mode in modes:
            selection["actions"][mode] = str(form_id)
    return selection


def validate_form_selection(
    document: Any,
    *,
    organization: Organization,
    entity_id: UUID,
) -> dict[str, Any]:
    selection = parse_form_selection(document)
    form_ids = selected_form_ids(selection)
    forms = {
        str(form.id): form
        for form in Form.objects.filter(
            organization=organization,
            entity_id=entity_id,
            status=Form.Status.ACTIVE,
            pk__in=form_ids,
        )
    }
    if set(forms) != form_ids:
        raise ValidationError({"selection": "Selected forms must be active forms on this entity."})
    for mode, form_id in selection["actions"].items():
        if form_id is None:
            continue
        definition = parse_form_definition(
            forms[form_id].draft_definition,
            form_id=forms[form_id].id,
            entity_id=entity_id,
        )
        if mode not in definition["modes"]:
            raise ValidationError({"actions": "Selected forms must support the bound action."})
    for entry in selection["views"]:
        definition = parse_form_definition(
            forms[entry["formId"]].draft_definition,
            form_id=forms[entry["formId"]].id,
            entity_id=entity_id,
        )
        if "view" not in definition["modes"]:
            raise ValidationError({"views": "Selected view forms must support view mode."})
        from views.models import View

        exists = View.objects.filter(
            organization=organization,
            entity_id=entity_id,
            pk=entry["viewId"],
            status=View.Status.ACTIVE,
        ).exists()
        if not exists:
            raise ValidationError({"views": "Form view bindings must reference an active view."})
    return selection


def resolve_selected_form_id(
    selection: dict[str, Any],
    *,
    mode: str,
    view_id: UUID | None = None,
) -> UUID:
    parsed = parse_form_selection(selection)
    if mode not in ACTION_KEYS:
        raise ValidationError({"mode": "Enter a supported form mode."})
    if view_id is not None:
        view_key = str(view_id)
        for entry in parsed["views"]:
            if entry["viewId"] == view_key:
                return UUID(entry["formId"])
    form_id = parsed["actions"][mode]
    if form_id is None:
        raise ValidationError({"form": "Form not found."})
    return UUID(form_id)
