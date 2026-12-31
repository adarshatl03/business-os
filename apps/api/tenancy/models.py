from __future__ import annotations

import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower, Trim

from identity.email import EMAIL_MAX_LENGTH, normalize_email
from tenancy.slugs import SLUG_MAX_LENGTH, normalize_slug


class Organization(models.Model):
    """Isolation and data-ownership boundary. The UUID is immutable after create."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        CLOSING = "closing", "Closing"
        DELETED = "deleted", "Deleted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=SLUG_MAX_LENGTH, unique=True)
    name = models.CharField(max_length=120)
    timezone = models.CharField(max_length=64, default="UTC")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    policy_revision = models.PositiveIntegerField(default=1)
    last_metadata_exported_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["active", "suspended", "closing", "deleted"],
                ),
                name="tenancy_organization_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(slug=Lower("slug")),
                name="tenancy_organization_slug_normalized",
            ),
            models.CheckConstraint(
                condition=models.Q(policy_revision__gte=1),
                name="tenancy_organization_policy_revision_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="tenancy_organization_name_present",
            ),
        ]

    def __str__(self) -> str:
        return self.slug

    def clean(self) -> None:
        super().clean()
        self.slug = normalize_slug(self.slug)
        self.name = self.name.strip()
        if not self.name:
            raise ValidationError({"name": "Enter an organization name."})
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValidationError({"timezone": "Enter a valid IANA timezone."}) from exc

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.slug = normalize_slug(self.slug)
        self.name = self.name.strip()
        super().save(*args, **kwargs)


class Workspace(models.Model):
    """Application grouping inside one organization. Pilot has one default workspace."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="workspaces",
    )
    name = models.CharField(max_length=120)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="tenancy_workspace_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization"],
                condition=models.Q(is_default=True),
                name="tenancy_workspace_one_default",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="tenancy_workspace_name_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.name}"

    def clean(self) -> None:
        super().clean()
        self.name = self.name.strip()
        if not self.name:
            raise ValidationError({"name": "Enter a workspace name."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.name = self.name.strip()
        super().save(*args, **kwargs)


class Membership(models.Model):
    """User membership in one organization. Policy roles resolve through RoleAssignment."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked"

    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MEMBER = "member", "Member"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.MEMBER)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="tenancy_membership_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "user"],
                condition=models.Q(status="active"),
                name="tenancy_membership_unique_active",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "revoked"]),
                name="tenancy_membership_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=["owner", "member"]),
                name="tenancy_membership_role_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "user"],
                name="tenancy_member_org_user_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.user_id}"


class Invitation(models.Model):
    """Single-use organization invitation. Only the token digest is stored."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"

    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MEMBER = "member", "Member"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="invitations",
    )
    email = models.EmailField(max_length=EMAIL_MAX_LENGTH)
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.MEMBER)
    token_digest = models.CharField(max_length=64, unique=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_invitations",
    )
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="tenancy_invitation_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=models.Q(status="pending"),
                name="tenancy_invitation_unique_pending",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "accepted", "revoked", "expired"]),
                name="tenancy_invitation_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=["owner", "member"]),
                name="tenancy_invitation_role_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(email=Lower(Trim("email"))),
                name="tenancy_invitation_email_normalized",
            ),
            models.CheckConstraint(
                condition=models.Q(expires_at__gt=models.F("created_at")),
                name="tenancy_invitation_expires_after_created",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "email", "status"],
                name="tenancy_invite_org_email_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"invitation:{self.organization_id}:{self.email}"

    def clean(self) -> None:
        super().clean()
        self.email = normalize_email(self.email)

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.email = normalize_email(self.email)
        super().save(*args, **kwargs)


class OrganizationDeletionRequest(models.Model):
    """Persisted tenant deletion request. Creating it does not delete rows."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="deletion_requests",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="organization_deletion_requests",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="tenancy_deletion_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization"],
                condition=models.Q(status="pending"),
                name="tenancy_deletion_unique_pending",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "cancelled"]),
                name="tenancy_deletion_status_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"deletion:{self.organization_id}:{self.status}"
