from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.utils import timezone

from identity.models import User
from identity.tokens import digest_token, generate_token
from tenancy.models import Invitation, Membership, Organization, Workspace
from tenancy.slugs import normalize_slug
from tenancy.testing import bind_tenant, create_organization


def _active_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class SlugNormalizationTests(TestCase):
    def test_normalize_slug_lowercases_and_strips(self) -> None:
        self.assertEqual(normalize_slug("  Acme-Tools  "), "acme-tools")

    def test_normalize_slug_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValidationError):
            normalize_slug("acme_tools")
        with self.assertRaises(ValidationError):
            normalize_slug("-acme")
        with self.assertRaises(ValidationError):
            normalize_slug("")


class OrganizationModelTests(TestCase):
    def test_uses_postgresql(self) -> None:
        self.assertEqual(connection.vendor, "postgresql")

    def test_create_organization_keeps_immutable_uuid(self) -> None:
        organization = create_organization(slug="Acme-Tools", name=" Acme Tools ")
        original_id = organization.id
        organization.refresh_from_db()
        self.assertEqual(organization.id, original_id)
        self.assertEqual(organization.slug, "acme-tools")
        self.assertEqual(organization.name, "Acme Tools")
        self.assertEqual(organization.status, Organization.Status.ACTIVE)
        self.assertEqual(organization.policy_revision, 1)
        organization.name = "Acme Tools Ltd"
        organization.save()
        organization.refresh_from_db()
        self.assertEqual(organization.id, original_id)

    def test_duplicate_slug_is_rejected(self) -> None:
        create_organization(slug="acme-tools", name="Acme Tools")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                create_organization(slug="ACME-TOOLS", name="Other Acme")

    def test_unnormalized_slug_is_rejected_by_database(self) -> None:
        organization = create_organization(slug="northwind", name="Northwind")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                bind_tenant(organization)
                Organization.objects.filter(pk=organization.pk).update(slug="Northwind")

    def test_invalid_status_is_rejected_by_database(self) -> None:
        organization = create_organization(slug="status-org", name="Status Org")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                bind_tenant(organization)
                Organization.objects.filter(pk=organization.pk).update(status="unknown")

    def test_invalid_timezone_is_rejected(self) -> None:
        organization = Organization(slug="tz-org", name="Timezone Org", timezone="Not/AZone")
        with self.assertRaises(ValidationError):
            organization.full_clean()


class WorkspaceModelTests(TestCase):
    def setUp(self) -> None:
        self.organization = create_organization(slug="workspace-org", name="Workspace Org")

    def test_one_default_workspace_per_organization(self) -> None:
        Workspace.objects.create(
            organization=self.organization,
            name="Default",
            is_default=True,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Workspace.objects.create(
                    organization=self.organization,
                    name="Second default",
                    is_default=True,
                )

    def test_workspaces_in_different_organizations_can_both_be_default(self) -> None:
        other = create_organization(slug="other-org", name="Other Org")
        bind_tenant(self.organization)
        Workspace.objects.create(organization=self.organization, name="Default", is_default=True)
        bind_tenant(other)
        workspace = Workspace.objects.create(organization=other, name="Default", is_default=True)
        self.assertTrue(workspace.is_default)


class MembershipModelTests(TestCase):
    def setUp(self) -> None:
        self.organization = create_organization(slug="member-org", name="Member Org")
        self.user = _active_user("member@example.com")

    def test_unique_active_membership(self) -> None:
        Membership.objects.create(
            organization=self.organization,
            user=self.user,
            role=Membership.Role.OWNER,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Membership.objects.create(
                    organization=self.organization,
                    user=self.user,
                    role=Membership.Role.MEMBER,
                )

    def test_revoked_membership_does_not_block_a_new_active_row(self) -> None:
        Membership.objects.create(
            organization=self.organization,
            user=self.user,
            role=Membership.Role.MEMBER,
            status=Membership.Status.REVOKED,
        )
        membership = Membership.objects.create(
            organization=self.organization,
            user=self.user,
            role=Membership.Role.MEMBER,
        )
        self.assertEqual(membership.status, Membership.Status.ACTIVE)

    def test_same_user_can_belong_to_two_organizations(self) -> None:
        other = create_organization(slug="second-org", name="Second Org")
        bind_tenant(self.organization)
        Membership.objects.create(organization=self.organization, user=self.user)
        bind_tenant(other)
        membership = Membership.objects.create(organization=other, user=self.user)
        self.assertEqual(membership.organization_id, other.id)


class InvitationModelTests(TestCase):
    def setUp(self) -> None:
        self.organization = create_organization(slug="invite-org", name="Invite Org")
        self.owner = _active_user("owner@example.com")

    def _invite(self, email: str, *, status: str = Invitation.Status.PENDING) -> Invitation:
        return Invitation.objects.create(
            organization=self.organization,
            email=email,
            role=Invitation.Role.MEMBER,
            token_digest=digest_token(generate_token()),
            status=status,
            invited_by=self.owner,
            expires_at=timezone.now() + timedelta(days=7),
        )

    def test_invitation_stores_normalized_email_and_digest_only(self) -> None:
        invitation = self._invite("  Invitee@Example.COM ")
        invitation.refresh_from_db()
        self.assertEqual(invitation.email, "invitee@example.com")
        self.assertEqual(len(invitation.token_digest), 64)

    def test_duplicate_pending_invitation_is_rejected(self) -> None:
        self._invite("invitee@example.com")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self._invite("INVITEE@example.com")

    def test_accepted_invitation_does_not_block_a_later_pending_invite(self) -> None:
        self._invite("invitee@example.com", status=Invitation.Status.ACCEPTED)
        invitation = self._invite("invitee@example.com")
        self.assertEqual(invitation.status, Invitation.Status.PENDING)

    def test_unnormalized_invitation_email_is_rejected_by_database(self) -> None:
        invitation = self._invite("invitee@example.com")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Invitation.objects.filter(pk=invitation.pk).update(email="Invitee@example.com")
