"""Draft application validation across current metadata surfaces."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from applications.models import Application, NavigationItem
from entities.choice_fields import is_choice_family
from entities.field_rules import (
    assert_definition_rule_graph,
    field_catalog,
    normalize_field_validation,
)
from entities.field_schema import validate_field_schema
from entities.models import Entity, EntityField, EntityFieldOption
from forms.models import Form
from forms.selection import validate_form_selection
from policy.models import FieldPermission, Role
from tenancy.models import Organization
from views.models import View
from views.schema import validate_view_definition

MAX_ISSUES = 100
SEEDED_FIELD_ROLES = ("employee", "manager", "auditor")


def validate_application_draft(
    *,
    organization: Organization,
    application_id: UUID,
) -> dict[str, Any]:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    issues: list[dict[str, str]] = []
    entities = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).order_by("alias", "id")
    )
    entity_ids = {entity.id for entity in entities}
    for entity in entities:
        _validate_entity(organization=organization, entity=entity, issues=issues)
    _validate_navigation(
        organization=organization,
        application=application,
        entity_ids=entity_ids,
        issues=issues,
    )
    return {
        "applicationId": str(application.id),
        "draftRevision": application.draft_revision,
        "valid": not issues,
        "issues": issues[:MAX_ISSUES],
    }


def _validate_entity(
    *,
    organization: Organization,
    entity: Entity,
    issues: list[dict[str, str]],
) -> None:
    fields = list(
        EntityField.objects.filter(organization=organization, entity=entity)
        .exclude(status=EntityField.Status.ARCHIVED)
        .order_by("sort_order", "id")
    )
    definitions: dict[str, dict[str, Any]] = {}
    for field in fields:
        path = f"entities.{entity.id}.fields.{field.id}"
        try:
            validate_field_schema(field)
        except ValidationError as exc:
            _append_issue(issues, path, "INVALID_FIELD", _first_error(exc))
        if is_choice_family(field.field_type):
            has_option = EntityFieldOption.objects.filter(
                organization=organization,
                field=field,
                status=EntityFieldOption.Status.ACTIVE,
            ).exists()
            if not has_option:
                _append_issue(
                    issues,
                    path,
                    "CHOICE_OPTIONS_REQUIRED",
                    "Choice fields need at least one active option.",
                )
        _validate_field_permissions(
            organization=organization,
            field=field,
            path=path,
            issues=issues,
        )
        definitions[str(field.id)] = {
            "type": field.field_type,
            "configuration": field.configuration or {},
            "validation": field.validation or [],
        }
    catalog = field_catalog(definitions)
    for field in fields:
        path = f"entities.{entity.id}.fields.{field.id}.validation"
        try:
            normalize_field_validation(field.validation, fields=catalog)
        except ValidationError as exc:
            _append_issue(issues, path, "INVALID_RULE", _first_error(exc))
    try:
        assert_definition_rule_graph(definitions)
    except ValidationError:
        _append_issue(
            issues,
            f"entities.{entity.id}.fields",
            "RECURSIVE_RULES",
            "Field rules cannot contain recursive references.",
        )
    path = f"entities.{entity.id}.formSelection"
    try:
        selection = validate_form_selection(
            entity.draft_form_selection,
            organization=organization,
            entity_id=entity.id,
        )
    except ValidationError as exc:
        _append_issue(issues, path, "INVALID_FORM_SELECTION", _first_error(exc))
        return
    for entry in selection["views"]:
        view_exists = View.objects.filter(
            organization=organization,
            entity=entity,
            pk=entry["viewId"],
            status=View.Status.ACTIVE,
        ).exists()
        if not view_exists:
            _append_issue(
                issues,
                f"{path}.views.{entry['viewId']}",
                "FORM_VIEW_MISSING",
                "Form view bindings must reference an active view on this entity.",
            )
    views = View.objects.filter(
        organization=organization,
        entity=entity,
        status=View.Status.ACTIVE,
    ).order_by("alias", "id")
    for view in views:
        view_path = f"entities.{entity.id}.views.{view.id}"
        try:
            validate_view_definition(
                view.draft_definition,
                organization=organization,
                entity=entity,
                view_id=view.id,
            )
        except ValidationError as exc:
            _append_issue(issues, view_path, "INVALID_VIEW", _first_error(exc))
    active_forms = Form.objects.filter(
        organization=organization,
        entity=entity,
        status=Form.Status.ACTIVE,
    ).exists()
    if active_forms and not any(selection["actions"].values()):
        _append_issue(
            issues,
            path,
            "FORM_SELECTION_REQUIRED",
            "Active forms need a create, edit or view selection before publish.",
        )


def _validate_field_permissions(
    *,
    organization: Organization,
    field: EntityField,
    path: str,
    issues: list[dict[str, str]],
) -> None:
    for role_key in SEEDED_FIELD_ROLES:
        role = Role.objects.filter(organization=organization, key=role_key).first()
        if role is None:
            _append_issue(
                issues,
                f"{path}.permissions",
                "MISSING_ROLE",
                "Seeded field permission roles are missing.",
            )
            return
        exists = FieldPermission.objects.filter(
            organization=organization,
            role=role,
            field_id=field.id,
        ).exists()
        if not exists:
            _append_issue(
                issues,
                f"{path}.permissions",
                "MISSING_FIELD_PERMISSION",
                "Each active field needs seeded role field permissions.",
            )
            return


def _validate_navigation(
    *,
    organization: Organization,
    application: Application,
    entity_ids: set[UUID],
    issues: list[dict[str, str]],
) -> None:
    items = NavigationItem.objects.filter(
        organization=organization,
        application=application,
    ).order_by("sort_order", "id")
    for item in items:
        path = f"navigation.{item.id}"
        if item.target_entity_id and item.target_entity_id not in entity_ids:
            _append_issue(
                issues,
                path,
                "NAVIGATION_ENTITY_MISSING",
                "Navigation items must reference an active entity on this application.",
            )
        if item.target_view_id:
            view = View.objects.filter(
                organization=organization,
                application=application,
                pk=item.target_view_id,
                status=View.Status.ACTIVE,
            ).first()
            if view is None or view.entity_id not in entity_ids:
                _append_issue(
                    issues,
                    path,
                    "NAVIGATION_VIEW_MISSING",
                    "Navigation items must reference an active view on this application.",
                )


def _append_issue(
    issues: list[dict[str, str]],
    path: str,
    code: str,
    message: str,
) -> None:
    if len(issues) >= MAX_ISSUES:
        return
    issues.append({"path": path, "code": code, "message": message})


def _first_error(exc: ValidationError) -> str:
    if hasattr(exc, "message_dict"):
        for messages in exc.message_dict.values():
            if isinstance(messages, list) and messages:
                return str(messages[0])
            if messages:
                return str(messages)
    if exc.messages:
        return str(exc.messages[0])
    return "The draft configuration is invalid."
