from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.services import append_audit_event
from identity.email import normalize_email
from identity.models import User
from identity.reauth import reauthenticate
from identity.tokens import digest_token, generate_token
from tenancy.db_context import set_db_tenant_id
from tenancy.exceptions import UniqueConflict
from tenancy.models import (
    Invitation,
    Membership,
    Organization,
    OrganizationDeletionRequest,
    Workspace,
)
from tenancy.slugs import normalize_slug

SAFE_INVITE_FAILURE = "The invitation is invalid or expired."

DEFAULT_WORKSPACE_NAME = "Default"


def provision_organization(
    *,
    actor: User,
    name: str,
    slug: str,
    timezone: str = "UTC",
) -> Organization:
    if not actor.is_authenticated or not actor.is_active:
        raise ValidationError("Authentication required.")
    organization = Organization(name=name, slug=normalize_slug(slug), timezone=timezone or "UTC")
    organization.full_clean(validate_unique=False)
    try:
        with transaction.atomic():
            set_db_tenant_id(organization.id)
            organization.save()
            Workspace.objects.create(
                organization=organization,
                name=DEFAULT_WORKSPACE_NAME,
                is_default=True,
            )
            owner_membership = Membership.objects.create(
                organization=organization,
                user=actor,
                role=Membership.Role.OWNER,
                status=Membership.Status.ACTIVE,
            )
            from policy.seeding import initialize_organization_policy

            initialize_organization_policy(
                organization=organization,
                owner_membership=owner_membership,
            )
    except IntegrityError as exc:
        raise UniqueConflict() from exc
    return organization


def update_organization_settings(
    *,
    organization: Organization,
    name: str | None = None,
    timezone: str | None = None,
    actor: User | None = None,
) -> Organization:
    before = {"name": organization.name, "timezone": organization.timezone}
    if name is not None:
        organization.name = name
    if timezone is not None:
        organization.timezone = timezone
    organization.full_clean(validate_unique=False)
    with transaction.atomic():
        organization.save()
        if actor is not None:
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="organization",
                target_id=organization.id,
                event="organization.settings.update",
                before=before,
                after={"name": organization.name, "timezone": organization.timezone},
            )
    return organization


def list_organization_members(*, organization: Organization) -> list[Membership]:
    return list(
        Membership.objects.select_related("user")
        .filter(organization=organization, status=Membership.Status.ACTIVE)
        .order_by("user__email")
    )


def build_organization_export(*, organization: Organization) -> dict:
    """Return the current tenant metadata package before E18 record sections are merged."""
    workspaces = list(
        Workspace.objects.filter(organization=organization).order_by("-is_default", "name")
    )
    members = list_organization_members(organization=organization)
    invitations = list(
        Invitation.objects.filter(organization=organization).order_by("created_at", "email")
    )
    return {
        "organization": organization,
        "workspaces": workspaces,
        "members": members,
        "invitations": invitations,
    }


def _lock_organization(organization: Organization) -> Organization:
    locked = Organization.objects.select_for_update().filter(pk=organization.pk).first()
    if locked is None:
        raise ValidationError({"organization": "Organization not found."})
    return locked


def _active_owner_count(*, organization: Organization) -> int:
    list(
        Membership.objects.select_for_update().filter(
            organization=organization,
            role=Membership.Role.OWNER,
            status=Membership.Status.ACTIVE,
        )
    )
    return Membership.objects.filter(
        organization=organization,
        role=Membership.Role.OWNER,
        status=Membership.Status.ACTIVE,
    ).count()


def _bump_policy_revision(organization: Organization) -> None:
    organization.policy_revision += 1
    organization.save(update_fields=["policy_revision", "updated_at"])


def assign_membership_role(
    *,
    organization: Organization,
    membership_id,
    role: str,
    actor: User | None = None,
) -> Membership:
    if role not in {Membership.Role.OWNER, Membership.Role.MEMBER}:
        raise ValidationError({"role": "Enter a valid membership role."})
    with transaction.atomic():
        locked_organization = _lock_organization(organization)
        membership = (
            Membership.objects.select_for_update()
            .filter(
                organization=locked_organization,
                pk=membership_id,
                status=Membership.Status.ACTIVE,
            )
            .first()
        )
        if membership is None:
            raise ValidationError({"membership": "Member not found."})
        if (
            membership.role == Membership.Role.OWNER
            and role != Membership.Role.OWNER
            and _active_owner_count(organization=locked_organization) <= 1
        ):
            raise ValidationError({"role": "The last owner cannot be demoted."})
        if membership.role != role:
            previous_role = membership.role
            membership.role = role
            membership.save(update_fields=["role", "updated_at"])
            from policy.seeding import sync_membership_role_assignment

            sync_membership_role_assignment(membership=membership)
            _bump_policy_revision(locked_organization)
            if actor is not None:
                append_audit_event(
                    organization=locked_organization,
                    actor=actor,
                    target_type="membership",
                    target_id=membership.id,
                    event="organization.members.role",
                    before={"role": previous_role},
                    after={"role": membership.role},
                )
        return membership


def revoke_membership(
    *,
    organization: Organization,
    membership_id,
    actor: User | None = None,
) -> Membership:
    with transaction.atomic():
        locked_organization = _lock_organization(organization)
        membership = (
            Membership.objects.select_for_update()
            .select_related("user")
            .filter(
                organization=locked_organization,
                pk=membership_id,
                status=Membership.Status.ACTIVE,
            )
            .first()
        )
        if membership is None:
            raise ValidationError({"membership": "Member not found."})
        if (
            membership.role == Membership.Role.OWNER
            and _active_owner_count(organization=locked_organization) <= 1
        ):
            raise ValidationError({"membership": "The last owner cannot be removed."})
        membership.status = Membership.Status.REVOKED
        membership.save(update_fields=["status", "updated_at"])
        _bump_policy_revision(locked_organization)
        if actor is not None:
            append_audit_event(
                organization=locked_organization,
                actor=actor,
                target_type="membership",
                target_id=membership.id,
                event="organization.members.revoke",
                before={"status": Membership.Status.ACTIVE},
                after={"status": membership.status},
            )
        return membership


def transfer_ownership(
    *,
    actor: User,
    organization: Organization,
    membership_id,
    password: str,
    totp_code: str | None = None,
) -> tuple[Membership, Membership]:
    with transaction.atomic():
        locked_organization = _lock_organization(organization)
        actor_membership = (
            Membership.objects.select_for_update()
            .filter(
                organization=locked_organization,
                user=actor,
                status=Membership.Status.ACTIVE,
                role=Membership.Role.OWNER,
            )
            .first()
        )
        if actor_membership is None:
            raise ValidationError({"organization": "Organization not found."})
        reauthenticate(actor=actor, password=password, totp_code=totp_code)
        target = (
            Membership.objects.select_for_update()
            .select_related("user")
            .filter(
                organization=locked_organization,
                pk=membership_id,
                status=Membership.Status.ACTIVE,
            )
            .first()
        )
        if target is None:
            raise ValidationError({"membershipId": "Member not found."})
        if target.pk == actor_membership.pk:
            raise ValidationError({"membershipId": "Choose another active member."})
        if target.role == Membership.Role.OWNER:
            raise ValidationError({"membershipId": "That member is already an owner."})
        target.role = Membership.Role.OWNER
        target.save(update_fields=["role", "updated_at"])
        actor_membership.role = Membership.Role.MEMBER
        actor_membership.save(update_fields=["role", "updated_at"])
        from policy.seeding import sync_membership_role_assignment

        sync_membership_role_assignment(membership=target)
        sync_membership_role_assignment(membership=actor_membership)
        if _active_owner_count(organization=locked_organization) < 1:
            raise ValidationError({"membershipId": "The last owner cannot be removed."})
        _bump_policy_revision(locked_organization)
        append_audit_event(
            organization=locked_organization,
            actor=actor,
            target_type="organization",
            target_id=locked_organization.id,
            event="organization.owner.transfer",
            before={"ownerMembershipId": str(actor_membership.id)},
            after={"ownerMembershipId": str(target.id)},
        )
        actor_membership.refresh_from_db()
        target.refresh_from_db()
        return actor_membership, target


def close_organization(
    *,
    actor: User,
    organization: Organization,
    password: str,
    totp_code: str | None = None,
) -> Organization:
    with transaction.atomic():
        locked = _lock_organization(organization)
        if locked.status != Organization.Status.ACTIVE:
            raise ValidationError({"status": "Only an active organization can be closed."})
        reauthenticate(actor=actor, password=password, totp_code=totp_code)
        locked.status = Organization.Status.CLOSING
        locked.policy_revision += 1
        locked.last_metadata_exported_at = None
        locked.save(
            update_fields=[
                "status",
                "policy_revision",
                "last_metadata_exported_at",
                "updated_at",
            ]
        )
        append_audit_event(
            organization=locked,
            actor=actor,
            target_type="organization",
            target_id=locked.id,
            event="organization.close",
            before={"status": Organization.Status.ACTIVE},
            after={"status": locked.status},
        )
        return locked


def record_metadata_export(
    *,
    organization: Organization,
    actor: User | None = None,
) -> Organization:
    with transaction.atomic():
        locked = _lock_organization(organization)
        locked.last_metadata_exported_at = timezone.now()
        locked.save(update_fields=["last_metadata_exported_at", "updated_at"])
        if actor is not None:
            append_audit_event(
                organization=locked,
                actor=actor,
                target_type="organization",
                target_id=locked.id,
                event="organization.export",
                after={"exported": True},
            )
        return locked


def pending_deletion_request(*, organization: Organization) -> OrganizationDeletionRequest | None:
    return OrganizationDeletionRequest.objects.filter(
        organization=organization,
        status=OrganizationDeletionRequest.Status.PENDING,
    ).first()


def create_deletion_request(
    *,
    actor: User,
    organization: Organization,
    password: str,
    totp_code: str | None = None,
) -> OrganizationDeletionRequest:
    with transaction.atomic():
        locked = _lock_organization(organization)
        if locked.status != Organization.Status.CLOSING:
            raise ValidationError({"status": "Close the organization before requesting deletion."})
        if locked.last_metadata_exported_at is None:
            raise ValidationError({"export": "Export tenant metadata before requesting deletion."})
        reauthenticate(actor=actor, password=password, totp_code=totp_code)
        existing = (
            OrganizationDeletionRequest.objects.select_for_update()
            .filter(
                organization=locked,
                status=OrganizationDeletionRequest.Status.PENDING,
            )
            .first()
        )
        if existing is not None:
            raise UniqueConflict("A deletion request is already pending.")
        try:
            request_row = OrganizationDeletionRequest.objects.create(
                organization=locked,
                requested_by=actor,
                status=OrganizationDeletionRequest.Status.PENDING,
            )
            append_audit_event(
                organization=locked,
                actor=actor,
                target_type="deletion_request",
                target_id=request_row.id,
                event="organization.deletion.request",
                after={"status": request_row.status},
            )
            return request_row
        except IntegrityError as exc:
            raise UniqueConflict("A deletion request is already pending.") from exc


def reopen_organization(
    *,
    actor: User,
    organization: Organization,
    password: str,
    totp_code: str | None = None,
) -> Organization:
    with transaction.atomic():
        locked = _lock_organization(organization)
        if locked.status != Organization.Status.CLOSING:
            raise ValidationError({"status": "Only a closing organization can be reopened."})
        reauthenticate(actor=actor, password=password, totp_code=totp_code)
        OrganizationDeletionRequest.objects.filter(
            organization=locked,
            status=OrganizationDeletionRequest.Status.PENDING,
        ).update(
            status=OrganizationDeletionRequest.Status.CANCELLED,
            updated_at=timezone.now(),
        )
        locked.status = Organization.Status.ACTIVE
        locked.policy_revision += 1
        locked.save(update_fields=["status", "policy_revision", "updated_at"])
        append_audit_event(
            organization=locked,
            actor=actor,
            target_type="organization",
            target_id=locked.id,
            event="organization.reopen",
            before={"status": Organization.Status.CLOSING},
            after={"status": locked.status},
        )
        return locked


def suspend_organization(*, organization: Organization) -> Organization:
    """Operator-only status change. Tenant APIs cannot suspend or unsuspend."""
    with transaction.atomic():
        locked = _lock_organization(organization)
        if locked.status != Organization.Status.ACTIVE:
            raise ValidationError({"status": "Only an active organization can be suspended."})
        locked.status = Organization.Status.SUSPENDED
        locked.policy_revision += 1
        locked.save(update_fields=["status", "policy_revision", "updated_at"])
        return locked


def unsuspend_organization(*, organization: Organization) -> Organization:
    """Operator-only status change. Tenant APIs cannot suspend or unsuspend."""
    with transaction.atomic():
        locked = _lock_organization(organization)
        if locked.status != Organization.Status.SUSPENDED:
            raise ValidationError({"status": "Only a suspended organization can be unsuspended."})
        locked.status = Organization.Status.ACTIVE
        locked.policy_revision += 1
        locked.save(update_fields=["status", "policy_revision", "updated_at"])
        return locked


def mark_organization_deleted(*, organization: Organization) -> Organization:
    """Reserved for orchestrated deletion. Does not remove tenant rows."""
    with transaction.atomic():
        locked = _lock_organization(organization)
        if locked.status != Organization.Status.CLOSING:
            raise ValidationError({"status": "Only a closing organization can be marked deleted."})
        if pending_deletion_request(organization=locked) is None:
            raise ValidationError(
                {"deletion": "A pending deletion request is required before marking deleted."}
            )
        locked.status = Organization.Status.DELETED
        locked.policy_revision += 1
        locked.save(update_fields=["status", "policy_revision", "updated_at"])
        return locked


def list_actor_organizations(*, actor: User) -> list[Organization]:
    memberships = (
        Membership.objects.select_related("organization")
        .filter(
            user=actor,
            status=Membership.Status.ACTIVE,
            organization__status__in=[
                Organization.Status.ACTIVE,
                Organization.Status.SUSPENDED,
                Organization.Status.CLOSING,
            ],
        )
        .order_by("organization__slug")
    )
    return [membership.organization for membership in memberships]


class InvitationFailed(Exception):
    pass


def _lookup_invitation_for_accept(invitation_id, digest: str) -> dict | None:  # type: ignore[no-untyped-def]
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, organization_id, email, role, status, expires_at, organization_status
            FROM tenancy_lookup_invitation_for_accept(%s, %s)
            """,
            [invitation_id, digest],
        )
        row = cursor.fetchone()
    if row is None:
        return None
    return {
        "id": row[0],
        "organization_id": row[1],
        "email": row[2],
        "role": row[3],
        "status": row[4],
        "expires_at": row[5],
        "organization_status": row[6],
    }


def _send_invitation_email(*, invitation: Invitation, raw_token: str) -> None:
    send_mail(
        subject="You are invited to a BusinessOS organization",
        message=(
            "Use this invitation ID and token to join the organization.\n\n"
            f"{invitation.id}\n"
            f"{raw_token}\n\n"
            "If you were not expecting this invitation, ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[invitation.email],
        fail_silently=False,
    )


def issue_invitation(
    *,
    actor: User,
    organization: Organization,
    email: str,
    role: str = Membership.Role.MEMBER,
) -> Invitation:
    normalized = normalize_email(email)
    if role not in {Membership.Role.OWNER, Membership.Role.MEMBER}:
        raise ValidationError({"role": "Enter a valid invitation role."})
    now = timezone.now()
    Invitation.objects.filter(
        organization=organization,
        email=normalized,
        status=Invitation.Status.PENDING,
        expires_at__lte=now,
    ).update(status=Invitation.Status.EXPIRED, updated_at=now)
    if Membership.objects.filter(
        organization=organization,
        user__email=normalized,
        status=Membership.Status.ACTIVE,
    ).exists():
        raise UniqueConflict("That user is already an active member.")
    raw_token = generate_token()
    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                organization=organization,
                email=normalized,
                role=role,
                token_digest=digest_token(raw_token),
                status=Invitation.Status.PENDING,
                invited_by=actor,
                expires_at=now + timedelta(seconds=settings.TENANCY_INVITATION_TTL_SECONDS),
            )
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="invitation",
                target_id=invitation.id,
                event="organization.invitation.issue",
                after={"email": invitation.email, "role": invitation.role},
            )
    except IntegrityError as exc:
        raise UniqueConflict("A pending invitation already exists for that email.") from exc
    _send_invitation_email(invitation=invitation, raw_token=raw_token)
    return invitation


def list_pending_invitations(*, organization: Organization) -> list[Invitation]:
    now = timezone.now()
    Invitation.objects.filter(
        organization=organization,
        status=Invitation.Status.PENDING,
        expires_at__lte=now,
    ).update(status=Invitation.Status.EXPIRED, updated_at=now)
    return list(
        Invitation.objects.filter(
            organization=organization,
            status=Invitation.Status.PENDING,
        ).order_by("email")
    )


def revoke_invitation(
    *,
    organization: Organization,
    invitation_id,
    actor: User | None = None,
) -> Invitation:  # type: ignore[no-untyped-def]
    now = timezone.now()
    with transaction.atomic():
        invitation = (
            Invitation.objects.select_for_update()
            .filter(organization=organization, pk=invitation_id)
            .first()
        )
        if invitation is None:
            raise InvitationFailed(SAFE_INVITE_FAILURE)
        if invitation.status != Invitation.Status.PENDING:
            raise InvitationFailed(SAFE_INVITE_FAILURE)
        invitation.status = Invitation.Status.REVOKED
        invitation.used_at = now
        invitation.save(update_fields=["status", "used_at", "updated_at"])
        if actor is not None:
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="invitation",
                target_id=invitation.id,
                event="organization.invitation.revoke",
                before={"status": Invitation.Status.PENDING},
                after={"status": invitation.status},
            )
        return invitation


def accept_invitation(*, actor: User, invitation_id, raw_token: str) -> Membership:  # type: ignore[no-untyped-def]
    if not isinstance(raw_token, str) or not raw_token.strip():
        raise InvitationFailed(SAFE_INVITE_FAILURE)
    digest = digest_token(raw_token.strip())
    now = timezone.now()
    expired = False
    membership: Membership | None = None
    with transaction.atomic():
        lookup = _lookup_invitation_for_accept(invitation_id, digest)
        if lookup is not None:
            set_db_tenant_id(lookup["organization_id"])
        invitation = (
            Invitation.objects.select_for_update()
            .select_related("organization")
            .filter(pk=invitation_id, token_digest=digest)
            .first()
        )
        if (
            invitation is not None
            and invitation.status == Invitation.Status.PENDING
            and invitation.expires_at <= now
        ):
            invitation.status = Invitation.Status.EXPIRED
            invitation.save(update_fields=["status", "updated_at"])
            expired = True
        elif (
            invitation is None
            or invitation.status != Invitation.Status.PENDING
            or invitation.organization.status != Organization.Status.ACTIVE
            or invitation.email != actor.email
        ):
            raise InvitationFailed(SAFE_INVITE_FAILURE)
        elif Membership.objects.filter(
            organization=invitation.organization,
            user=actor,
            status=Membership.Status.ACTIVE,
        ).exists():
            raise UniqueConflict("That user is already an active member.")
        else:
            membership = Membership.objects.create(
                organization=invitation.organization,
                user=actor,
                role=invitation.role,
                status=Membership.Status.ACTIVE,
            )
            from policy.seeding import sync_membership_role_assignment

            sync_membership_role_assignment(membership=membership)
            invitation.status = Invitation.Status.ACCEPTED
            invitation.used_at = now
            invitation.save(update_fields=["status", "used_at", "updated_at"])
    if expired or membership is None:
        raise InvitationFailed(SAFE_INVITE_FAILURE)
    return membership
