from __future__ import annotations

from uuid import UUID

from rest_framework.exceptions import PermissionDenied

from identity.models import User
from policy.authorization import authorize
from policy.record_scope import apply_record_scope
from policy.resolution import AuthorizationTarget, GrantDecision
from tenancy.access import get_visible_organization
from tenancy.lifecycle import require_organization_action
from tenancy.models import Membership, Organization


def require_record_action(
    *,
    actor: User,
    organization_id: UUID,
    action: str,
    entity_id: UUID | None = None,
    record_id: UUID | None = None,
    write: bool = False,
) -> tuple[Organization, Membership, GrantDecision]:
    organization, membership = get_visible_organization(
        actor=actor,
        organization_id=organization_id,
    )
    decision = authorize(
        membership=membership,
        action=action,
        target=AuthorizationTarget(
            organization_id=organization.id,
            entity_id=entity_id,
            record_id=record_id,
        ),
    )
    if not decision.allowed:
        raise PermissionDenied("You cannot manage this organization.")
    if write:
        require_organization_action(organization, "records")
    return organization, membership, decision


def require_schema_read(
    *,
    actor: User,
    organization_id: UUID,
    entity_id: UUID,
) -> tuple[Organization, Membership]:
    organization, membership = get_visible_organization(
        actor=actor,
        organization_id=organization_id,
    )
    record_decision = authorize(
        membership=membership,
        action="record.read",
        target=AuthorizationTarget(
            organization_id=organization.id,
            entity_id=entity_id,
        ),
    )
    configure_decision = authorize(
        membership=membership,
        action="application.configure",
        target=AuthorizationTarget(organization_id=organization.id),
    )
    if not record_decision.allowed and not configure_decision.allowed:
        raise PermissionDenied("You cannot manage this organization.")
    return organization, membership


def queryset_for_record_scope(
    queryset,
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
):  # type: ignore[no-untyped-def]
    return apply_record_scope(
        queryset,
        organization=organization,
        actor=actor,
        decision=decision,
    )
