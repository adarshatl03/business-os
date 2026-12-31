from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from tenancy.models import Membership, Organization


class Role(models.Model):
    """Tenant-scoped role. System roles are seeded; custom roles come later."""

    class Key(models.TextChoices):
        OWNER = "owner", "Owner"
        BUILDER = "builder", "Builder"
        MANAGER = "manager", "Manager"
        EMPLOYEE = "employee", "Employee"
        AUDITOR = "auditor", "Auditor"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="roles",
    )
    key = models.SlugField(max_length=32)
    name = models.CharField(max_length=120)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="policy_role_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "key"],
                name="policy_role_org_key_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(key=""),
                name="policy_role_key_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="policy_role_name_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.key}"

    def clean(self) -> None:
        super().clean()
        self.key = self.key.strip().lower()
        self.name = self.name.strip()
        if not self.key:
            raise ValidationError({"key": "Enter a role key."})
        if not self.name:
            raise ValidationError({"name": "Enter a role name."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.key = self.key.strip().lower()
        self.name = self.name.strip()
        super().save(*args, **kwargs)


class RoleAssignment(models.Model):
    """Role grant for one membership. Authorization still requires active membership."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    membership = models.ForeignKey(
        Membership,
        on_delete=models.CASCADE,
        related_name="role_assignments",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="policy_assignment_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "membership", "role"],
                name="policy_assignment_unique_membership_role",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.membership_id}:{self.role_id}"

    def clean(self) -> None:
        super().clean()
        if self.membership_id and self.membership.organization_id != self.organization_id:
            raise ValidationError(
                {"membership": "Membership must belong to the same organization."}
            )
        if self.role_id and self.role.organization_id != self.organization_id:
            raise ValidationError({"role": "Role must belong to the same organization."})


class PermissionPolicy(models.Model):
    """Allow or deny for one role, action and scope. Missing rows deny."""

    class ScopeType(models.TextChoices):
        ORGANIZATION = "organization", "Organization"
        WORKSPACE = "workspace", "Workspace"
        APPLICATION = "application", "Application"
        ENTITY = "entity", "Entity"
        RECORD = "record", "Record"
        FIELD = "field", "Field"
        WORKFLOW = "workflow", "Workflow"

    class Effect(models.TextChoices):
        ALLOW = "allow", "Allow"
        DENY = "deny", "Deny"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="permission_policies",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="policies",
    )
    scope_type = models.CharField(max_length=16, choices=ScopeType.choices)
    scope_id = models.UUIDField(null=True, blank=True)
    action = models.CharField(max_length=64)
    effect = models.CharField(max_length=8, choices=Effect.choices)
    predicate = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="policy_permission_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "role", "scope_type", "scope_id", "action", "effect"],
                name="policy_permission_unique_grant",
                nulls_distinct=False,
            ),
            models.CheckConstraint(
                condition=models.Q(
                    scope_type__in=[
                        "organization",
                        "workspace",
                        "application",
                        "entity",
                        "record",
                        "field",
                        "workflow",
                    ]
                ),
                name="policy_permission_scope_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(effect__in=["allow", "deny"]),
                name="policy_permission_effect_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(action=""),
                name="policy_permission_action_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.role_id}:{self.action}:{self.effect}"

    def clean(self) -> None:
        super().clean()
        self.action = self.action.strip()
        if not self.action:
            raise ValidationError({"action": "Enter an action."})
        if self.role_id and self.role.organization_id != self.organization_id:
            raise ValidationError({"role": "Role must belong to the same organization."})
        if self.scope_type == self.ScopeType.ORGANIZATION and self.scope_id is not None:
            raise ValidationError(
                {"scope_id": "Organization-scoped policies leave scope ID empty."}
            )
        if self.scope_type != self.ScopeType.ORGANIZATION and self.scope_id is None:
            raise ValidationError({"scope_id": "Enter a scope ID for this policy."})
        if not isinstance(self.predicate, dict):
            raise ValidationError({"predicate": "Predicate must be an object."})


class FieldPermission(models.Model):
    """Field read/write/hidden metadata. Entity field FKs are added when E09 exists."""

    class Access(models.TextChoices):
        HIDDEN = "hidden", "Hidden"
        READ = "read", "Read"
        WRITE = "write", "Write"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="field_permissions",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="field_permissions",
    )
    field_id = models.UUIDField()
    access = models.CharField(max_length=8, choices=Access.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="policy_field_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "role", "field_id"],
                name="policy_field_unique_role_field",
            ),
            models.CheckConstraint(
                condition=models.Q(access__in=["hidden", "read", "write"]),
                name="policy_field_access_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.role_id}:{self.field_id}:{self.access}"

    def clean(self) -> None:
        super().clean()
        if self.role_id and self.role.organization_id != self.organization_id:
            raise ValidationError({"role": "Role must belong to the same organization."})


class SupportGrant(models.Model):
    """Time-limited operator access. Approval does not create membership or a session switch."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked"
        EXPIRED = "expired", "Expired"

    class Scope(models.TextChoices):
        MEMBERS = "members", "Members"
        RECORDS = "records", "Records"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="support_grants",
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_grants",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="requested_support_grants",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_support_grants",
    )
    reason = models.CharField(max_length=255)
    scope = models.CharField(max_length=16, choices=Scope.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    duration_minutes = models.PositiveIntegerField()
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="policy_support_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "operator"],
                condition=models.Q(status__in=["pending", "active"]),
                name="policy_support_unique_open_operator",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "active", "revoked", "expired"]),
                name="policy_support_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(scope__in=["members", "records"]),
                name="policy_support_scope_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason=""),
                name="policy_support_reason_present",
            ),
            models.CheckConstraint(
                condition=models.Q(duration_minutes__gte=5) & models.Q(duration_minutes__lte=120),
                name="policy_support_duration_bounds",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization_id}:{self.operator_id}:{self.status}"

    def clean(self) -> None:
        super().clean()
        self.reason = self.reason.strip()
        if not self.reason:
            raise ValidationError({"reason": "Enter a support reason."})
