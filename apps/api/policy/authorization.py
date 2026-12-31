from __future__ import annotations

from uuid import UUID

from identity.models import User
from policy.actions import PROTECTED_ACTIONS, SUPPORT_ACTIONS
from policy.cache import get_cached_decision, store_cached_decision
from policy.models import SupportGrant
from policy.resolution import AuthorizationTarget, GrantDecision, resolve_action
from policy.support import active_support_grant
from tenancy.models import Membership, Organization


def _revalidate_membership(membership: Membership | None) -> Membership | None:
    if membership is None:
        return None
    return Membership.objects.select_related("organization").filter(pk=membership.pk).first()


def authorize(
    *,
    membership: Membership | None,
    action: str,
    target: AuthorizationTarget,
) -> GrantDecision:
    """Central grant check. Unknown or ungranted actions deny."""

    normalized = action.strip()
    if normalized not in PROTECTED_ACTIONS:
        return GrantDecision(
            allowed=False,
            reason="unknown_action",
            record_scopes=frozenset(),
            unrestricted=False,
            field_access=None,
            matched_scope=None,
        )
    current = _revalidate_membership(membership)
    if current is None:
        return resolve_action(membership=None, action=normalized, target=target)
    cached = get_cached_decision(
        organization=current.organization,
        membership=current,
        action=normalized,
        target=target,
    )
    if cached is not None:
        if current.status != Membership.Status.ACTIVE:
            return resolve_action(membership=current, action=normalized, target=target)
        return cached
    decision = resolve_action(membership=current, action=normalized, target=target)
    if current.status == Membership.Status.ACTIVE:
        store_cached_decision(
            organization=current.organization,
            membership=current,
            action=normalized,
            target=target,
            decision=decision,
        )
    return decision


def authorize_support(*, actor: User | None, action: str, organization_id: UUID) -> GrantDecision:
    """Support data access requires MFA and an unexpired owner-approved grant."""

    denied = GrantDecision(
        allowed=False,
        reason="default_deny",
        record_scopes=frozenset(),
        unrestricted=False,
        field_access=None,
        matched_scope=None,
    )
    if actor is None or not actor.is_authenticated or not actor.is_active:
        return GrantDecision(
            allowed=False,
            reason="missing_membership",
            record_scopes=frozenset(),
            unrestricted=False,
            field_access=None,
            matched_scope=None,
        )
    normalized = action.strip()
    if normalized not in SUPPORT_ACTIONS:
        return GrantDecision(
            allowed=False,
            reason="unknown_action",
            record_scopes=frozenset(),
            unrestricted=False,
            field_access=None,
            matched_scope=None,
        )
    if not actor.is_privileged or not actor.mfa_enabled:
        return denied
    organization = Organization.objects.filter(pk=organization_id).first()
    if organization is None:
        return denied
    required_scope = SupportGrant.Scope.RECORDS if normalized == "support.records.read" else None
    grant = active_support_grant(
        organization=organization,
        operator=actor,
        required_scope=required_scope,
    )
    if grant is None:
        return denied
    return GrantDecision(
        allowed=True,
        reason="allow",
        record_scopes=frozenset({"all"} if grant.scope == SupportGrant.Scope.RECORDS else set()),
        unrestricted=grant.scope == SupportGrant.Scope.RECORDS,
        field_access=None,
        matched_scope="organization",
    )
