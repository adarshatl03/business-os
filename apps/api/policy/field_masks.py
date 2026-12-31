from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.models import EntityField
from entities.system_fields import is_system_family
from policy.models import FieldPermission, Role
from policy.resolution import resolve_field_access, resolve_field_access_map
from records.canonical import canonical_field_id
from tenancy.models import Membership, Organization

_DEFAULT_READ_ROLES = ("manager", "auditor")
_DEFAULT_WRITE_ROLE = "employee"


def field_access_for(*, membership: Membership, field_id: UUID) -> str:
    return resolve_field_access(membership=membership, field_id=field_id).access


def readable_field_ids(*, membership: Membership, field_ids: list[UUID] | set[UUID]) -> set[str]:
    readable: set[str] = set()
    decisions = resolve_field_access_map(membership=membership, field_ids=field_ids)
    for field_id, decision in decisions.items():
        if decision.access in {FieldPermission.Access.READ, FieldPermission.Access.WRITE}:
            readable.add(str(field_id))
    return readable


def writable_field_ids(*, membership: Membership, field_ids: list[UUID] | set[UUID]) -> set[str]:
    writable: set[str] = set()
    decisions = resolve_field_access_map(membership=membership, field_ids=field_ids)
    for field_id, decision in decisions.items():
        if decision.access == FieldPermission.Access.WRITE:
            writable.add(str(field_id))
    return writable


def mask_record_data(
    *,
    membership: Membership,
    data: Any,
    readable: set[str] | None = None,
) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    field_ids: list[UUID] = []
    canonical_items: list[tuple[str, Any]] = []
    for raw_key, value in data.items():
        try:
            field_id = canonical_field_id(raw_key)
        except ValidationError:
            continue
        field_ids.append(UUID(field_id))
        canonical_items.append((field_id, value))
    allowed = readable
    if allowed is None:
        allowed = readable_field_ids(membership=membership, field_ids=field_ids)
    return {field_id: value for field_id, value in canonical_items if field_id in allowed}


def reject_unwritable_keys(
    *,
    membership: Membership,
    payload: Any,
    container: str,
) -> None:
    if payload is None:
        return
    if not isinstance(payload, (dict, list)):
        return
    raw_keys = list(payload) if isinstance(payload, dict) else list(payload)
    errors: dict[str, str] = {}
    hid_invisible = False
    for raw_key in raw_keys:
        try:
            field_id = canonical_field_id(raw_key)
        except ValidationError:
            continue
        access = field_access_for(membership=membership, field_id=UUID(field_id))
        if access == FieldPermission.Access.WRITE:
            continue
        if access == FieldPermission.Access.READ:
            errors[field_id] = "This field cannot be written."
            continue
        hid_invisible = True
    if hid_invisible:
        errors[container] = "One or more fields cannot be written."
    if errors:
        raise ValidationError(errors)


def scrub_invisible_field_errors(
    *,
    membership: Membership,
    errors: dict[str, Any],
) -> dict[str, Any]:
    scrubbed: dict[str, Any] = {}
    hid_invisible = False
    for key, value in errors.items():
        try:
            field_id = canonical_field_id(key)
        except ValidationError:
            scrubbed[key] = value
            continue
        access = field_access_for(membership=membership, field_id=UUID(field_id))
        if access == FieldPermission.Access.HIDDEN:
            hid_invisible = True
            continue
        scrubbed[field_id] = value
    if hid_invisible and not scrubbed:
        scrubbed["non_field_errors"] = ["Record validation failed."]
    elif hid_invisible:
        scrubbed.setdefault("non_field_errors", ["Record validation failed."])
    return scrubbed


def seed_default_field_permissions(*, organization: Organization, field: EntityField) -> None:
    writable = not field.read_only and not is_system_family(field.field_type)
    employee_access = FieldPermission.Access.WRITE if writable else FieldPermission.Access.READ
    grants = [(_DEFAULT_WRITE_ROLE, employee_access)]
    grants.extend((role_key, FieldPermission.Access.READ) for role_key in _DEFAULT_READ_ROLES)
    for role_key, access in grants:
        role = Role.objects.filter(organization=organization, key=role_key).first()
        if role is None:
            continue
        FieldPermission.objects.get_or_create(
            organization=organization,
            role=role,
            field_id=field.id,
            defaults={"access": access},
        )
