from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

LOOKUP_FAMILY = ("user", "lookup")
APPROVED_LOOKUP_DELETE_POLICIES = frozenset({"restrict"})


def is_lookup_family(field_type: str) -> bool:
    return field_type in LOOKUP_FAMILY


def canonical_lookup_id(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError({"value": "Lookup values must be UUID strings."})
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise ValidationError({"value": "Lookup values must be UUID strings."}) from exc


def normalize_lookup_configuration(field, field_type: str, configuration: Any) -> dict[str, Any]:
    if not is_lookup_family(field_type):
        raise ValidationError({"field_type": "Lookup validation requires a user or lookup type."})
    if configuration in (None, ""):
        configuration = {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    if field_type == "user":
        if configuration:
            raise ValidationError({"configuration": "User lookup fields do not accept extra keys."})
        return {}
    unknown = sorted(set(configuration) - {"targetEntityId", "deletePolicy"})
    if unknown:
        raise ValidationError(
            {"configuration": "Record lookup fields only accept targetEntityId and deletePolicy."}
        )
    target = configuration.get("targetEntityId")
    if not isinstance(target, str):
        raise ValidationError({"configuration": "targetEntityId must be an entity UUID."})
    try:
        target_id = UUID(target)
    except ValueError as exc:
        raise ValidationError({"configuration": "targetEntityId must be an entity UUID."}) from exc
    _require_allowed_target_entity(field, target_id)
    delete_policy = configuration.get("deletePolicy", "restrict")
    if delete_policy not in APPROVED_LOOKUP_DELETE_POLICIES:
        raise ValidationError(
            {
                "configuration": (
                    "Lookup delete policy must be restrict until another policy is approved."
                )
            }
        )
    normalized = {"targetEntityId": str(target_id)}
    if "deletePolicy" in configuration:
        normalized["deletePolicy"] = "restrict"
    return normalized


def _require_allowed_target_entity(field, target_id: UUID) -> None:  # type: ignore[no-untyped-def]
    from entities.models import Entity

    if field is None or not getattr(field, "entity_id", None):
        raise ValidationError({"configuration": "Record lookup fields need a source entity."})
    source = field.entity
    target = Entity.objects.filter(pk=target_id).first()
    if target is None:
        raise ValidationError({"configuration": "targetEntityId must name an existing entity."})
    if target.organization_id != field.organization_id:
        raise ValidationError(
            {"configuration": "Lookup targets must belong to the same organization."}
        )
    if target.application_id != source.application_id:
        raise ValidationError(
            {"configuration": "Lookup targets must belong to the same application."}
        )
    if target.status != Entity.Status.ACTIVE:
        raise ValidationError({"configuration": "Lookup targets must be active entities."})


def validate_user_lookup_value(*, field, value: Any, required: bool = False) -> str | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    user_id = canonical_lookup_id(value)
    from tenancy.models import Membership

    membership = Membership.objects.filter(
        organization_id=field.organization_id,
        user_id=user_id,
        status=Membership.Status.ACTIVE,
    ).first()
    if membership is None:
        raise ValidationError({"value": "User lookup values must be active organization members."})
    return user_id


def validate_record_lookup_value(*, value: Any, required: bool = False) -> str | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    return canonical_lookup_id(value)


def validate_lookup_field_definition(
    *,
    field,
    field_type: str,
    configuration: Any,
    default_value: Any,
    required: bool,
) -> dict[str, Any]:
    normalized = normalize_lookup_configuration(field, field_type, configuration)
    if default_value is not None:
        if field_type == "user":
            validate_user_lookup_value(field=field, value=default_value, required=required)
        else:
            validate_record_lookup_value(value=default_value, required=required)
    return normalized
