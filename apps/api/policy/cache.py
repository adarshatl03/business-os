from __future__ import annotations

from django.core.cache import cache

from policy.models import RoleAssignment
from policy.resolution import AuthorizationTarget, GrantDecision
from tenancy.models import Membership, Organization
from tenancy.scope import tenant_cache_key

PERMISSION_CACHE_TTL_SECONDS = 30


def permission_cache_key(
    *,
    organization: Organization,
    membership: Membership,
    action: str,
    target: AuthorizationTarget,
) -> str:
    assignment_stamp = ",".join(
        sorted(
            str(role_id)
            for role_id in RoleAssignment.objects.filter(
                organization=organization,
                membership=membership,
            ).values_list("role_id", flat=True)
        )
    )
    return tenant_cache_key(
        organization.id,
        "perm",
        str(membership.id),
        str(organization.policy_revision),
        assignment_stamp or "none",
        action,
        str(target.workspace_id or ""),
        str(target.application_id or ""),
        str(target.entity_id or ""),
        str(target.record_id or ""),
        str(target.field_id or ""),
        str(target.workflow_id or ""),
    )


def get_cached_decision(
    *,
    organization: Organization,
    membership: Membership,
    action: str,
    target: AuthorizationTarget,
) -> GrantDecision | None:
    payload = cache.get(
        permission_cache_key(
            organization=organization,
            membership=membership,
            action=action,
            target=target,
        )
    )
    if not isinstance(payload, dict):
        return None
    return GrantDecision(
        allowed=bool(payload["allowed"]),
        reason=str(payload["reason"]),
        record_scopes=frozenset(payload.get("record_scopes") or []),
        unrestricted=bool(payload["unrestricted"]),
        field_access=payload.get("field_access"),
        matched_scope=payload.get("matched_scope"),
    )


def store_cached_decision(
    *,
    organization: Organization,
    membership: Membership,
    action: str,
    target: AuthorizationTarget,
    decision: GrantDecision,
) -> None:
    cache.set(
        permission_cache_key(
            organization=organization,
            membership=membership,
            action=action,
            target=target,
        ),
        {
            "allowed": decision.allowed,
            "reason": decision.reason,
            "record_scopes": sorted(decision.record_scopes),
            "unrestricted": decision.unrestricted,
            "field_access": decision.field_access,
            "matched_scope": decision.matched_scope,
        },
        timeout=PERMISSION_CACHE_TTL_SECONDS,
    )
