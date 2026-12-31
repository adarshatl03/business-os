from __future__ import annotations

from uuid import UUID

from rest_framework.exceptions import NotFound, PermissionDenied

from identity.models import User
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


def require_owner(*, actor: User, organization_id: UUID) -> tuple[Organization, Membership]:
    organization, membership = get_visible_organization(
        actor=actor,
        organization_id=organization_id,
    )
    if membership.role != Membership.Role.OWNER:
        raise PermissionDenied("You cannot manage this organization.")
    return organization, membership


def require_owner_action(
    *, actor: User, organization_id: UUID, action: str
) -> tuple[Organization, Membership]:
    organization, membership = require_owner(actor=actor, organization_id=organization_id)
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
