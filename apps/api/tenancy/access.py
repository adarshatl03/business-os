from __future__ import annotations

from uuid import UUID

from rest_framework.exceptions import NotFound, PermissionDenied

from identity.models import User
from policy.actions import LIFECYCLE_POLICY_ACTIONS
from policy.authorization import authorize
from policy.resolution import AuthorizationTarget
from tenancy.db_context import set_db_tenant_id
from tenancy.lifecycle import READ_STATUSES, require_organization_action
from tenancy.models import Membership, Organization


def get_visible_organization(
    *, actor: User, organization_id: UUID
) -> tuple[Organization, Membership]:
    organization = Organization.objects.filter(
        pk=organization_id,
        status__in=READ_STATUSES,
    ).first()
    membership = None
    if organization is not None:
        membership = Membership.objects.filter(
            organization=organization,
            user=actor,
            status=Membership.Status.ACTIVE,
        ).first()
    if organization is None or membership is None:
        raise NotFound("Organization not found.")
    set_db_tenant_id(organization.id)
    return organization, membership


def require_authorized(
    *, actor: User, organization_id: UUID, action: str
) -> tuple[Organization, Membership]:
    organization, membership = get_visible_organization(
        actor=actor,
        organization_id=organization_id,
    )
    decision = authorize(
        membership=membership,
        action=action,
        target=AuthorizationTarget(organization_id=organization.id),
    )
    if not decision.allowed:
        raise PermissionDenied("You cannot manage this organization.")
    return organization, membership


def require_owner(*, actor: User, organization_id: UUID) -> tuple[Organization, Membership]:
    return require_authorized(
        actor=actor,
        organization_id=organization_id,
        action="organization.members.manage",
    )


def require_owner_action(
    *, actor: User, organization_id: UUID, action: str
) -> tuple[Organization, Membership]:
    policy_action = LIFECYCLE_POLICY_ACTIONS.get(action)
    if policy_action is None:
        raise PermissionDenied("You cannot manage this organization.")
    organization, membership = require_authorized(
        actor=actor,
        organization_id=organization_id,
        action=policy_action,
    )
    require_organization_action(organization, action)
    return organization, membership


def get_operator_organization(*, actor: User, organization_id: UUID) -> Organization:
    """Bind the requested tenant after operator authorization. Hide deleted organizations."""
    if not actor.is_privileged:
        raise PermissionDenied("Operator access required.")
    if not actor.mfa_enabled:
        raise PermissionDenied("Complete MFA enrollment before using operator access.")
    set_db_tenant_id(organization_id)
    organization = (
        Organization.objects.filter(pk=organization_id)
        .exclude(status=Organization.Status.DELETED)
        .first()
    )
    if organization is None:
        raise NotFound("Organization not found.")
    return organization
