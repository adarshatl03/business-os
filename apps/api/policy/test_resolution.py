from uuid import uuid4

from django.core import mail
from django.test import TestCase
from django.utils import timezone

from identity.models import User
from policy.models import FieldPermission, PermissionPolicy, Role, RoleAssignment
from policy.resolution import (
    AuthorizationTarget,
    resolve_action,
    resolve_field_access,
    resolve_field_access_map,
)
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class ResolutionTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("resolve-owner@example.com")
        self.member = _activate_user("resolve-member@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Resolution Org",
            slug="resolution-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.member.email,
            role=Membership.Role.MEMBER,
        )
        self.member_membership = accept_invitation(
            actor=self.member,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.organization)
        self.owner_membership = Membership.objects.select_related("organization").get(
            organization=self.organization,
            user=self.owner,
        )
        self.member_membership = Membership.objects.select_related("organization").get(
            pk=self.member_membership.pk,
        )
        self.target = AuthorizationTarget(organization_id=self.organization.id)

    def _assign(self, membership: Membership, role_key: str) -> None:
        role = Role.objects.get(organization=self.organization, key=role_key)
        RoleAssignment.objects.get_or_create(
            organization=self.organization,
            membership=membership,
            role=role,
        )

    def test_seeded_roles_do_not_imply_record_access_for_owner_or_builder(self) -> None:
        owner_read = resolve_action(
            membership=self.owner_membership,
            action="record.read",
            target=self.target,
        )
        self.assertFalse(owner_read.allowed)
        self.assertEqual(owner_read.reason, "default_deny")

        owner_settings = resolve_action(
            membership=self.owner_membership,
            action="organization.settings.update",
            target=self.target,
        )
        self.assertTrue(owner_settings.allowed)
        self.assertTrue(owner_settings.unrestricted)

        RoleAssignment.objects.filter(membership=self.member_membership).delete()
        self._assign(self.member_membership, "builder")
        builder_read = resolve_action(
            membership=self.member_membership,
            action="record.read",
            target=self.target,
        )
        self.assertFalse(builder_read.allowed)
        builder_configure = resolve_action(
            membership=self.member_membership,
            action="application.configure",
            target=self.target,
        )
        self.assertTrue(builder_configure.allowed)

    def test_employee_record_read_keeps_own_scope(self) -> None:
        decision = resolve_action(
            membership=self.member_membership,
            action="record.read",
            target=self.target,
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.record_scopes, frozenset({"own"}))
        self.assertFalse(decision.unrestricted)

    def test_multiple_roles_union_allows_and_deny_wins_at_same_scope(self) -> None:
        self._assign(self.member_membership, "manager")
        union = resolve_action(
            membership=self.member_membership,
            action="record.read",
            target=self.target,
        )
        self.assertTrue(union.allowed)
        self.assertEqual(union.record_scopes, frozenset({"own", "assigned"}))

        auditor = Role.objects.get(organization=self.organization, key="auditor")
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=auditor,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.read",
            effect=PermissionPolicy.Effect.DENY,
        )
        self._assign(self.member_membership, "auditor")
        denied = resolve_action(
            membership=self.member_membership,
            action="record.read",
            target=self.target,
        )
        self.assertFalse(denied.allowed)
        self.assertEqual(denied.reason, "explicit_deny")

    def test_more_specific_scope_outranks_broader_grant(self) -> None:
        entity_id = uuid4()
        employee = Role.objects.get(organization=self.organization, key="employee")
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.update",
            effect=PermissionPolicy.Effect.DENY,
        )
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee,
            scope_type=PermissionPolicy.ScopeType.ENTITY,
            scope_id=entity_id,
            action="record.update",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": "own"},
        )
        specific = resolve_action(
            membership=self.member_membership,
            action="record.update",
            target=AuthorizationTarget(
                organization_id=self.organization.id,
                entity_id=entity_id,
            ),
        )
        self.assertTrue(specific.allowed)
        self.assertEqual(specific.matched_scope, PermissionPolicy.ScopeType.ENTITY)

        other_entity = resolve_action(
            membership=self.member_membership,
            action="record.update",
            target=AuthorizationTarget(
                organization_id=self.organization.id,
                entity_id=uuid4(),
            ),
        )
        self.assertFalse(other_entity.allowed)
        self.assertEqual(other_entity.reason, "explicit_deny")

    def test_workspace_application_record_and_workflow_scopes_require_matching_ids(self) -> None:
        employee = Role.objects.get(organization=self.organization, key="employee")
        workspace_id = uuid4()
        application_id = uuid4()
        record_id = uuid4()
        workflow_id = uuid4()
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee,
            scope_type=PermissionPolicy.ScopeType.WORKSPACE,
            scope_id=workspace_id,
            action="workspace.read",
            effect=PermissionPolicy.Effect.ALLOW,
        )
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee,
            scope_type=PermissionPolicy.ScopeType.APPLICATION,
            scope_id=application_id,
            action="application.read",
            effect=PermissionPolicy.Effect.ALLOW,
        )
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee,
            scope_type=PermissionPolicy.ScopeType.RECORD,
            scope_id=record_id,
            action="record.read",
            effect=PermissionPolicy.Effect.DENY,
        )
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee,
            scope_type=PermissionPolicy.ScopeType.WORKFLOW,
            scope_id=workflow_id,
            action="workflow.approve",
            effect=PermissionPolicy.Effect.ALLOW,
        )

        self.assertTrue(
            resolve_action(
                membership=self.member_membership,
                action="workspace.read",
                target=AuthorizationTarget(
                    organization_id=self.organization.id,
                    workspace_id=workspace_id,
                ),
            ).allowed
        )
        self.assertFalse(
            resolve_action(
                membership=self.member_membership,
                action="workspace.read",
                target=AuthorizationTarget(
                    organization_id=self.organization.id,
                    workspace_id=uuid4(),
                ),
            ).allowed
        )
        self.assertTrue(
            resolve_action(
                membership=self.member_membership,
                action="application.read",
                target=AuthorizationTarget(
                    organization_id=self.organization.id,
                    application_id=application_id,
                ),
            ).allowed
        )
        record_decision = resolve_action(
            membership=self.member_membership,
            action="record.read",
            target=AuthorizationTarget(
                organization_id=self.organization.id,
                record_id=record_id,
            ),
        )
        self.assertFalse(record_decision.allowed)
        self.assertEqual(record_decision.reason, "explicit_deny")
        self.assertTrue(
            resolve_action(
                membership=self.member_membership,
                action="workflow.approve",
                target=AuthorizationTarget(
                    organization_id=self.organization.id,
                    workflow_id=workflow_id,
                ),
            ).allowed
        )

    def test_field_hidden_wins_and_blocks_an_otherwise_allowed_action(self) -> None:
        field_id = uuid4()
        employee = Role.objects.get(organization=self.organization, key="employee")
        auditor = Role.objects.get(organization=self.organization, key="auditor")
        FieldPermission.objects.create(
            organization=self.organization,
            role=employee,
            field_id=field_id,
            access=FieldPermission.Access.WRITE,
        )
        FieldPermission.objects.create(
            organization=self.organization,
            role=auditor,
            field_id=field_id,
            access=FieldPermission.Access.HIDDEN,
        )
        writable = resolve_field_access(membership=self.member_membership, field_id=field_id)
        self.assertEqual(writable.access, FieldPermission.Access.WRITE)

        self._assign(self.member_membership, "auditor")
        hidden = resolve_field_access(membership=self.member_membership, field_id=field_id)
        self.assertEqual(hidden.access, FieldPermission.Access.HIDDEN)
        self.assertEqual(hidden.reason, "explicit_deny")

        blocked = resolve_action(
            membership=self.member_membership,
            action="record.read",
            target=AuthorizationTarget(
                organization_id=self.organization.id,
                field_id=field_id,
            ),
        )
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.reason, "field_hidden")

        missing = resolve_field_access(membership=self.member_membership, field_id=uuid4())
        self.assertEqual(missing.access, FieldPermission.Access.HIDDEN)
        self.assertEqual(missing.reason, "default_deny")

        missing_id = uuid4()
        batched = resolve_field_access_map(
            membership=self.member_membership,
            field_ids=[field_id, missing_id],
        )
        self.assertEqual(batched[field_id].access, FieldPermission.Access.HIDDEN)
        self.assertEqual(batched[field_id].reason, "explicit_deny")
        self.assertEqual(batched[missing_id].access, FieldPermission.Access.HIDDEN)
        self.assertEqual(batched[missing_id].reason, "default_deny")

    def test_fail_closed_for_missing_inactive_foreign_and_unknown_inputs(self) -> None:
        self.assertEqual(
            resolve_action(
                membership=None,
                action="record.read",
                target=self.target,
            ).reason,
            "missing_membership",
        )
        self.member_membership.status = Membership.Status.REVOKED
        self.member_membership.save(update_fields=["status", "updated_at"])
        self.assertEqual(
            resolve_action(
                membership=self.member_membership,
                action="record.read",
                target=self.target,
            ).reason,
            "inactive_membership",
        )

        foreign_owner = _activate_user("resolve-foreign@example.com")
        foreign_org = provision_organization(
            actor=foreign_owner,
            name="Foreign Org",
            slug="resolution-foreign",
        )
        bind_tenant(self.organization)
        self.assertEqual(
            resolve_action(
                membership=self.owner_membership,
                action="organization.settings.update",
                target=AuthorizationTarget(organization_id=foreign_org.id),
            ).reason,
            "tenant_mismatch",
        )
        self.assertEqual(
            resolve_action(
                membership=self.owner_membership,
                action="   ",
                target=self.target,
            ).reason,
            "unknown_action",
        )
        self.assertEqual(
            resolve_action(
                membership=self.owner_membership,
                action="record.explode",
                target=self.target,
            ).reason,
            "default_deny",
        )

    def test_invalid_predicate_fails_closed(self) -> None:
        employee = Role.objects.get(organization=self.organization, key="employee")
        PermissionPolicy.objects.filter(
            organization=self.organization,
            role=employee,
            action="record.read",
        ).update(predicate={"record_scope": "team"})
        decision = resolve_action(
            membership=self.member_membership,
            action="record.read",
            target=self.target,
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "invalid_policy")
