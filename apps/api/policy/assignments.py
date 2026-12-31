from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from audit.services import append_audit_event
from identity.models import User
from policy.catalog import SYSTEM_ROLES
from policy.models import Role, RoleAssignment
from tenancy.models import Membership, Organization

SYSTEM_ROLE_KEYS = {item["key"] for item in SYSTEM_ROLES}


def list_roles(*, organization: Organization) -> list[Role]:
    return list(Role.objects.filter(organization=organization).order_by("key", "id"))


def list_membership_roles(
    *,
    organization: Organization,
    membership_id: UUID,
) -> tuple[Membership, list[Role]]:
    membership = (
        Membership.objects.filter(
            organization=organization,
            pk=membership_id,
            status=Membership.Status.ACTIVE,
        )
        .select_related("user")
        .first()
    )
    if membership is None:
        raise ValidationError({"membership": "Member not found."})
    roles = list(
        Role.objects.filter(
            organization=organization,
            assignments__membership=membership,
        )
        .distinct()
        .order_by("key", "id")
    )
    return membership, roles


def _lock_organization(organization: Organization) -> Organization:
    return Organization.objects.select_for_update().get(pk=organization.pk)


def _bump_policy_revision(organization: Organization) -> None:
    organization.policy_revision += 1
    organization.save(update_fields=["policy_revision", "updated_at"])


def _active_owner_role_count(*, organization: Organization) -> int:
    return RoleAssignment.objects.filter(
        organization=organization,
        role__key=Role.Key.OWNER,
        membership__status=Membership.Status.ACTIVE,
    ).count()


def assign_membership_policy_role(
    *,
    actor: User,
    organization: Organization,
    membership_id: UUID,
    role_key: str,
) -> tuple[Membership, Role]:
    normalized = role_key.strip().lower()
    if normalized not in SYSTEM_ROLE_KEYS:
        raise ValidationError({"roleKey": "Enter a seeded role key."})
    with transaction.atomic():
        locked = _lock_organization(organization)
        membership = (
            Membership.objects.select_for_update()
            .filter(
                organization=locked,
                pk=membership_id,
                status=Membership.Status.ACTIVE,
            )
            .first()
        )
        if membership is None:
            raise ValidationError({"membership": "Member not found."})
        role = Role.objects.filter(organization=locked, key=normalized).first()
        if role is None:
            raise ValidationError({"roleKey": "That role is not available."})
        _assignment, created = RoleAssignment.objects.get_or_create(
            organization=locked,
            membership=membership,
            role=role,
        )
        if created:
            _bump_policy_revision(locked)
            append_audit_event(
                organization=locked,
                actor=actor,
                target_type="membership",
                target_id=membership.id,
                event="organization.roles.assign",
                after={"roleKey": role.key},
            )
        return membership, role


def revoke_membership_policy_role(
    *,
    actor: User,
    organization: Organization,
    membership_id: UUID,
    role_key: str,
) -> tuple[Membership, Role]:
    normalized = role_key.strip().lower()
    if normalized not in SYSTEM_ROLE_KEYS:
        raise ValidationError({"roleKey": "Enter a seeded role key."})
    with transaction.atomic():
        locked = _lock_organization(organization)
        membership = (
            Membership.objects.select_for_update()
            .filter(
                organization=locked,
                pk=membership_id,
                status=Membership.Status.ACTIVE,
            )
            .first()
        )
        if membership is None:
            raise ValidationError({"membership": "Member not found."})
        role = Role.objects.filter(organization=locked, key=normalized).first()
        if role is None:
            raise ValidationError({"roleKey": "That role is not available."})
        assignment = RoleAssignment.objects.filter(
            organization=locked,
            membership=membership,
            role=role,
        ).first()
        if assignment is None:
            raise ValidationError({"roleKey": "That role is not assigned."})
        if role.key == Role.Key.OWNER and _active_owner_role_count(organization=locked) <= 1:
            raise ValidationError({"roleKey": "The last owner role cannot be removed."})
        assignment.delete()
        _bump_policy_revision(locked)
        append_audit_event(
            organization=locked,
            actor=actor,
            target_type="membership",
            target_id=membership.id,
            event="organization.roles.revoke",
            before={"roleKey": role.key},
        )
        return membership, role
