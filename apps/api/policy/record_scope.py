from __future__ import annotations

from uuid import UUID

from django.db.models import Q, QuerySet

from identity.models import User
from policy.resolution import GrantDecision
from tenancy.models import Organization


def open_assigned_record_ids(*, organization: Organization, actor: User) -> list[UUID]:
    """Open workflow tasks land in E16. Assigned scope matches no records until then."""

    del organization, actor
    return []


def apply_record_scope(
    queryset: QuerySet,
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
) -> QuerySet:
    if not decision.allowed:
        return queryset.none()
    if decision.unrestricted or "all" in decision.record_scopes:
        return queryset

    predicate = Q()
    matched = False
    if "own" in decision.record_scopes:
        predicate |= Q(created_by=actor)
        matched = True
    if "assigned" in decision.record_scopes:
        predicate |= Q(
            pk__in=open_assigned_record_ids(organization=organization, actor=actor),
        )
        matched = True
    if not matched:
        return queryset.none()
    return queryset.filter(predicate)
