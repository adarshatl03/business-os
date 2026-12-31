from django.core import mail
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from policy.actions import PROTECTED_ACTIONS
from policy.authorization import authorize, authorize_support
from policy.models import Role, RoleAssignment
from policy.resolution import AuthorizationTarget
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str, *, staff: bool = False, mfa: bool = False) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.is_staff = staff
    user.mfa_enabled = mfa
    user.save()
    return user


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class AuthorizationServiceTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("authz-owner@example.com")
        self.member = _activate_user("authz-member@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Authz Org",
            slug="authz-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.member.email,
            role=Membership.Role.MEMBER,
        )
        membership = accept_invitation(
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
            pk=membership.pk,
        )
        self.target = AuthorizationTarget(organization_id=self.organization.id)

    def _assign(self, role_key: str) -> None:
        role = Role.objects.get(organization=self.organization, key=role_key)
        RoleAssignment.objects.get_or_create(
            organization=self.organization,
            membership=self.member_membership,
            role=role,
        )

    def test_protected_catalog_defaults_to_deny_without_a_grant(self) -> None:
        for action in sorted(PROTECTED_ACTIONS):
            decision = authorize(
                membership=self.owner_membership,
                action=action,
                target=self.target,
            )
            if action in {
                "organization.settings.update",
                "organization.members.manage",
                "organization.roles.manage",
                "organization.export",
                "organization.close",
                "support.grant.approve",
            }:
                self.assertTrue(decision.allowed, action)
            else:
                self.assertFalse(decision.allowed, action)
                self.assertEqual(decision.reason, "default_deny", action)

    def test_seeded_roles_allow_only_their_family_actions(self) -> None:
        self.assertTrue(
            authorize(
                membership=self.member_membership,
                action="record.create",
                target=self.target,
            ).allowed
        )
        self.assertFalse(
            authorize(
                membership=self.member_membership,
                action="record.delete",
                target=self.target,
            ).allowed
        )
        self.assertFalse(
            authorize(
                membership=self.member_membership,
                action="application.publish",
                target=self.target,
            ).allowed
        )
        self.assertFalse(
            authorize(
                membership=self.member_membership,
                action="file.attach",
                target=self.target,
            ).allowed
        )

        RoleAssignment.objects.filter(membership=self.member_membership).delete()
        self._assign("builder")
        self.assertTrue(
            authorize(
                membership=self.member_membership,
                action="application.publish",
                target=self.target,
            ).allowed
        )
        self.assertFalse(
            authorize(
                membership=self.member_membership,
                action="record.read",
                target=self.target,
            ).allowed
        )

        self._assign("manager")
        self.assertTrue(
            authorize(
                membership=self.member_membership,
                action="workflow.approve",
                target=self.target,
            ).allowed
        )
        self.assertFalse(
            authorize(
                membership=self.member_membership,
                action="task.complete",
                target=self.target,
            ).allowed
        )

        self.assertFalse(
            authorize(
                membership=self.owner_membership,
                action="record.export",
                target=self.target,
            ).allowed
        )
        self.assertTrue(
            authorize(
                membership=self.owner_membership,
                action="organization.export",
                target=self.target,
            ).allowed
        )

    def test_unknown_action_and_support_operations_deny(self) -> None:
        unknown = authorize(
            membership=self.owner_membership,
            action="record.explode",
            target=self.target,
        )
        self.assertFalse(unknown.allowed)
        self.assertEqual(unknown.reason, "unknown_action")

        owner_support = authorize(
            membership=self.owner_membership,
            action="support.records.read",
            target=self.target,
        )
        self.assertFalse(owner_support.allowed)

        operator = _activate_user("authz-operator@example.com", staff=True, mfa=True)
        denied = authorize_support(
            actor=operator,
            action="support.records.read",
            organization_id=self.organization.id,
        )
        self.assertFalse(denied.allowed)
        self.assertEqual(denied.reason, "default_deny")

        stranger = authorize_support(
            actor=self.member,
            action="support.records.read",
            organization_id=self.organization.id,
        )
        self.assertFalse(stranger.allowed)

    def test_owner_organization_routes_use_policy_grants(self) -> None:
        client = APIClient()
        client.force_login(self.member)
        denied = client.patch(
            f"/api/v1/organizations/{self.organization.id}",
            {"name": "Nope"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

        bind_tenant(self.organization)
        RoleAssignment.objects.filter(membership=self.owner_membership).delete()
        client.force_login(self.owner)
        missing_grant = client.patch(
            f"/api/v1/organizations/{self.organization.id}",
            {"name": "Still owner membership"},
            format="json",
        )
        self.assertEqual(missing_grant.status_code, 403)
