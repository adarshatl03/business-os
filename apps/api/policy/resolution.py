from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from policy.models import FieldPermission, PermissionPolicy, RoleAssignment
from tenancy.models import Membership, Organization

# Narrower scopes outrank broader ones. Roles themselves are not a privilege ladder:
# assigned grants combine, they do not inherit from a higher role name.
SCOPE_SPECIFICITY = {
    PermissionPolicy.ScopeType.ORGANIZATION: 0,
    PermissionPolicy.ScopeType.WORKSPACE: 1,
    PermissionPolicy.ScopeType.APPLICATION: 2,
    PermissionPolicy.ScopeType.ENTITY: 3,
    PermissionPolicy.ScopeType.RECORD: 4,
    PermissionPolicy.ScopeType.WORKFLOW: 4,
    PermissionPolicy.ScopeType.FIELD: 5,
}

RECORD_SCOPES = frozenset({"own", "assigned", "all"})
FIELD_ACCESS_RANK = {
    FieldPermission.Access.HIDDEN: 0,
    FieldPermission.Access.READ: 1,
    FieldPermission.Access.WRITE: 2,
}


@dataclass(frozen=True)
class AuthorizationTarget:
    organization_id: UUID
    workspace_id: UUID | None = None
    application_id: UUID | None = None
    entity_id: UUID | None = None
    record_id: UUID | None = None
    field_id: UUID | None = None
    workflow_id: UUID | None = None


@dataclass(frozen=True)
class GrantDecision:
    allowed: bool
    reason: str
    record_scopes: frozenset[str]
    unrestricted: bool
    field_access: str | None
    matched_scope: str | None


@dataclass(frozen=True)
class FieldDecision:
    access: str
    reason: str


def resolve_action(
    *,
    membership: Membership | None,
    action: str,
    target: AuthorizationTarget,
) -> GrantDecision:
    """Resolve allow/deny for one action. Missing grants deny."""

    denied = _deny("default_deny")
    if membership is None:
        return _deny("missing_membership")
    if membership.status != Membership.Status.ACTIVE:
        return _deny("inactive_membership")
    if membership.organization_id != target.organization_id:
        return _deny("tenant_mismatch")
    if membership.organization.status == Organization.Status.DELETED:
        return _deny("tenant_unavailable")

    normalized_action = action.strip()
    if not normalized_action:
        return _deny("unknown_action")

    role_ids = list(
        RoleAssignment.objects.filter(
            organization_id=membership.organization_id,
            membership=membership,
        ).values_list("role_id", flat=True)
    )
    if not role_ids:
        return denied

    matching: list[PermissionPolicy] = []
    for policy in PermissionPolicy.objects.filter(
        organization_id=membership.organization_id,
        role_id__in=role_ids,
        action=normalized_action,
    ):
        if policy.scope_type not in SCOPE_SPECIFICITY:
            return _deny("invalid_policy")
        if not _scope_matches(policy, target):
            continue
        if not _predicate_is_valid(policy.predicate):
            return _deny("invalid_policy")
        matching.append(policy)

    if not matching:
        decision = denied
    else:
        winning_rank = max(SCOPE_SPECIFICITY[policy.scope_type] for policy in matching)
        winners = [
            policy for policy in matching if SCOPE_SPECIFICITY[policy.scope_type] == winning_rank
        ]
        if any(policy.effect == PermissionPolicy.Effect.DENY for policy in winners):
            decision = GrantDecision(
                allowed=False,
                reason="explicit_deny",
                record_scopes=frozenset(),
                unrestricted=False,
                field_access=None,
                matched_scope=winners[0].scope_type,
            )
        elif any(policy.effect == PermissionPolicy.Effect.ALLOW for policy in winners):
            allows = [
                policy for policy in winners if policy.effect == PermissionPolicy.Effect.ALLOW
            ]
            record_scopes = frozenset(
                scope
                for policy in allows
                if (scope := policy.predicate.get("record_scope")) in RECORD_SCOPES
            )
            unrestricted = any(not policy.predicate.get("record_scope") for policy in allows)
            decision = GrantDecision(
                allowed=True,
                reason="allow",
                record_scopes=record_scopes,
                unrestricted=unrestricted,
                field_access=None,
                matched_scope=allows[0].scope_type,
            )
        else:
            decision = denied

    if target.field_id is None:
        return decision

    field = resolve_field_access(membership=membership, field_id=target.field_id)
    if not decision.allowed:
        return GrantDecision(
            allowed=False,
            reason=decision.reason,
            record_scopes=decision.record_scopes,
            unrestricted=decision.unrestricted,
            field_access=field.access,
            matched_scope=decision.matched_scope,
        )
    if field.access == FieldPermission.Access.HIDDEN:
        return GrantDecision(
            allowed=False,
            reason="field_hidden",
            record_scopes=frozenset(),
            unrestricted=False,
            field_access=field.access,
            matched_scope=decision.matched_scope,
        )
    return GrantDecision(
        allowed=True,
        reason=decision.reason,
        record_scopes=decision.record_scopes,
        unrestricted=decision.unrestricted,
        field_access=field.access,
        matched_scope=decision.matched_scope,
    )


def resolve_field_access(*, membership: Membership | None, field_id: UUID) -> FieldDecision:
    """Combine field masks across assigned roles. Hidden wins; missing rows hide."""

    return resolve_field_access_map(membership=membership, field_ids=[field_id])[field_id]


def resolve_field_access_map(
    *,
    membership: Membership | None,
    field_ids: list[UUID] | set[UUID],
) -> dict[UUID, FieldDecision]:
    unique_ids = list(dict.fromkeys(field_ids))
    hidden = FieldDecision(access=FieldPermission.Access.HIDDEN, reason="default_deny")
    if membership is None or membership.status != Membership.Status.ACTIVE:
        return {field_id: hidden for field_id in unique_ids}
    if membership.organization.status == Organization.Status.DELETED:
        unavailable = FieldDecision(
            access=FieldPermission.Access.HIDDEN,
            reason="tenant_unavailable",
        )
        return {field_id: unavailable for field_id in unique_ids}

    role_ids = list(
        RoleAssignment.objects.filter(
            organization_id=membership.organization_id,
            membership=membership,
        ).values_list("role_id", flat=True)
    )
    rows = list(
        FieldPermission.objects.filter(
            organization_id=membership.organization_id,
            role_id__in=role_ids,
            field_id__in=unique_ids,
        )
    )
    grouped: dict[UUID, list[FieldPermission]] = {field_id: [] for field_id in unique_ids}
    for row in rows:
        grouped.setdefault(row.field_id, []).append(row)
    decisions: dict[UUID, FieldDecision] = {}
    for field_id, field_rows in grouped.items():
        if not field_rows:
            decisions[field_id] = hidden
        elif any(row.access == FieldPermission.Access.HIDDEN for row in field_rows):
            decisions[field_id] = FieldDecision(
                access=FieldPermission.Access.HIDDEN,
                reason="explicit_deny",
            )
        else:
            access = max(field_rows, key=lambda row: FIELD_ACCESS_RANK[row.access]).access
            decisions[field_id] = FieldDecision(access=access, reason="allow")
    return decisions


def _scope_matches(policy: PermissionPolicy, target: AuthorizationTarget) -> bool:
    if policy.scope_type == PermissionPolicy.ScopeType.ORGANIZATION:
        return policy.scope_id is None
    scoped_id = {
        PermissionPolicy.ScopeType.WORKSPACE: target.workspace_id,
        PermissionPolicy.ScopeType.APPLICATION: target.application_id,
        PermissionPolicy.ScopeType.ENTITY: target.entity_id,
        PermissionPolicy.ScopeType.RECORD: target.record_id,
        PermissionPolicy.ScopeType.FIELD: target.field_id,
        PermissionPolicy.ScopeType.WORKFLOW: target.workflow_id,
    }.get(policy.scope_type)
    return scoped_id is not None and policy.scope_id == scoped_id


def _predicate_is_valid(predicate: object) -> bool:
    if not isinstance(predicate, dict):
        return False
    record_scope = predicate.get("record_scope")
    if record_scope is None:
        return True
    return record_scope in RECORD_SCOPES


def _deny(reason: str) -> GrantDecision:
    return GrantDecision(
        allowed=False,
        reason=reason,
        record_scopes=frozenset(),
        unrestricted=False,
        field_access=None,
        matched_scope=None,
    )
