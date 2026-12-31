from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from audit.services import append_audit_event
from identity.models import User
from policy.models import SupportGrant
from tenancy.exceptions import UniqueConflict
from tenancy.models import Membership, Organization
from tenancy.services import list_organization_members

MIN_DURATION_MINUTES = 5
MAX_DURATION_MINUTES = 120


def expire_stale_grants(*, organization: Organization) -> None:
    now = timezone.now()
    SupportGrant.objects.filter(
        organization=organization,
        status=SupportGrant.Status.ACTIVE,
        expires_at__lte=now,
    ).update(status=SupportGrant.Status.EXPIRED, updated_at=now)


def active_support_grant(
    *,
    organization: Organization,
    operator: User,
    required_scope: str | None = None,
) -> SupportGrant | None:
    expire_stale_grants(organization=organization)
    grant = (
        SupportGrant.objects.filter(
            organization=organization,
            operator=operator,
            status=SupportGrant.Status.ACTIVE,
            expires_at__gt=timezone.now(),
        )
        .order_by("-expires_at")
        .first()
    )
    if grant is None:
        return None
    if required_scope == SupportGrant.Scope.RECORDS and grant.scope != SupportGrant.Scope.RECORDS:
        return None
    return grant


def request_support_grant(
    *,
    actor: User,
    organization: Organization,
    reason: str,
    scope: str,
    duration_minutes: int,
) -> SupportGrant:
    if not actor.is_privileged or not actor.mfa_enabled:
        raise ValidationError({"operator": "Support grants require an MFA-enrolled operator."})
    cleaned_reason = reason.strip()
    if not cleaned_reason:
        raise ValidationError({"reason": "Enter a support reason."})
    if scope not in {SupportGrant.Scope.MEMBERS, SupportGrant.Scope.RECORDS}:
        raise ValidationError({"scope": "Enter a valid support scope."})
    if duration_minutes < MIN_DURATION_MINUTES or duration_minutes > MAX_DURATION_MINUTES:
        raise ValidationError({"durationMinutes": "Choose a duration from 5 to 120 minutes."})
    expire_stale_grants(organization=organization)
    try:
        with transaction.atomic():
            grant = SupportGrant.objects.create(
                organization=organization,
                operator=actor,
                requested_by=actor,
                reason=cleaned_reason,
                scope=scope,
                status=SupportGrant.Status.PENDING,
                duration_minutes=duration_minutes,
            )
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="support_grant",
                target_id=grant.id,
                event="support.grant.request",
                after={
                    "scope": grant.scope,
                    "durationMinutes": grant.duration_minutes,
                    "status": grant.status,
                },
                reason=grant.reason,
            )
            return grant
    except IntegrityError as exc:
        raise UniqueConflict("An open support grant already exists for that operator.") from exc


def approve_support_grant(
    *,
    actor: User,
    organization: Organization,
    grant_id: UUID,
) -> SupportGrant:
    expire_stale_grants(organization=organization)
    with transaction.atomic():
        grant = (
            SupportGrant.objects.select_for_update()
            .filter(organization=organization, pk=grant_id)
            .first()
        )
        if grant is None:
            raise ValidationError({"grant": "Support grant not found."})
        if grant.status != SupportGrant.Status.PENDING:
            raise ValidationError({"grant": "Only a pending support grant can be approved."})
        grant.status = SupportGrant.Status.ACTIVE
        grant.approved_by = actor
        grant.expires_at = timezone.now() + timedelta(minutes=grant.duration_minutes)
        grant.save(update_fields=["status", "approved_by", "expires_at", "updated_at"])
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="support_grant",
            target_id=grant.id,
            event="support.grant.approve",
            before={"status": SupportGrant.Status.PENDING},
            after={"status": grant.status, "expiresAt": grant.expires_at.isoformat()},
            reason=grant.reason,
        )
        return grant


def revoke_support_grant(
    *,
    actor: User,
    organization: Organization,
    grant_id: UUID,
) -> SupportGrant:
    expire_stale_grants(organization=organization)
    with transaction.atomic():
        grant = (
            SupportGrant.objects.select_for_update()
            .filter(organization=organization, pk=grant_id)
            .first()
        )
        if grant is None:
            raise ValidationError({"grant": "Support grant not found."})
        if grant.status not in {SupportGrant.Status.PENDING, SupportGrant.Status.ACTIVE}:
            raise ValidationError({"grant": "That support grant is already closed."})
        previous = grant.status
        grant.status = SupportGrant.Status.REVOKED
        grant.save(update_fields=["status", "updated_at"])
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="support_grant",
            target_id=grant.id,
            event="support.grant.revoke",
            before={"status": previous},
            after={"status": grant.status},
            reason=grant.reason,
        )
        return grant


def list_support_grants(*, organization: Organization) -> list[SupportGrant]:
    expire_stale_grants(organization=organization)
    return list(
        SupportGrant.objects.filter(organization=organization).order_by("-created_at", "id")
    )


def read_support_members(
    *,
    actor: User,
    organization: Organization,
) -> tuple[SupportGrant, list[Membership]]:
    grant = active_support_grant(organization=organization, operator=actor)
    if grant is None:
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="organization",
            target_id=organization.id,
            event="support.access.deny",
            after={"action": "support.members.read"},
            reason="missing_or_expired_grant",
        )
        raise PermissionDenied("An active support grant is required.")
    members = list_organization_members(organization=organization)
    append_audit_event(
        organization=organization,
        actor=actor,
        target_type="support_grant",
        target_id=grant.id,
        event="support.members.read",
        after={"scope": grant.scope, "memberCount": len(members)},
        reason=grant.reason,
    )
    return grant, members
