from __future__ import annotations

from policy.catalog import DEFAULT_POLICIES, SYSTEM_ROLES
from policy.models import PermissionPolicy, Role, RoleAssignment
from tenancy.models import Membership, Organization


def seed_system_roles(*, organization: Organization) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for item in SYSTEM_ROLES:
        role, _created = Role.objects.get_or_create(
            organization=organization,
            key=item["key"],
            defaults={"name": item["name"], "is_system": True},
        )
        if not role.is_system or role.name != item["name"]:
            role.is_system = True
            role.name = item["name"]
            role.save(update_fields=["is_system", "name", "updated_at"])
        roles[role.key] = role
    for item in DEFAULT_POLICIES:
        PermissionPolicy.objects.get_or_create(
            organization=organization,
            role=roles[item["role_key"]],
            scope_type=item["scope_type"],
            scope_id=None,
            action=item["action"],
            effect=item["effect"],
            defaults={"predicate": item["predicate"]},
        )
    return roles


def sync_membership_role_assignment(*, membership: Membership) -> None:
    roles = seed_system_roles(organization=membership.organization)
    desired_key = Role.Key.OWNER if membership.role == Membership.Role.OWNER else Role.Key.EMPLOYEE
    RoleAssignment.objects.get_or_create(
        organization=membership.organization,
        membership=membership,
        role=roles[desired_key],
    )
    opposite = roles[Role.Key.EMPLOYEE if desired_key == Role.Key.OWNER else Role.Key.OWNER]
    RoleAssignment.objects.filter(
        organization=membership.organization,
        membership=membership,
        role=opposite,
    ).delete()


def initialize_organization_policy(
    *,
    organization: Organization,
    owner_membership: Membership,
) -> None:
    seed_system_roles(organization=organization)
    sync_membership_role_assignment(membership=owner_membership)
