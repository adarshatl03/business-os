from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditEvent
from identity.models import User
from policy.authorization import authorize
from policy.models import RoleAssignment
from policy.resolution import AuthorizationTarget
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _activate_user(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _login(client: APIClient, email: str, password: str) -> None:
    response = client.post(
        "/api/v1/auth/login",
        {"email": email, "password": password},
        format="json",
    )
    if response.status_code != 200:
        raise AssertionError(response.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class RoleAssignmentApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("assign-owner@example.com", self.password)
        self.member = _activate_user("assign-member@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Assign Org",
            slug="assign-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.member.email,
            role=Membership.Role.MEMBER,
        )
        self.membership = accept_invitation(
            actor=self.member,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.organization)
        self.owner_membership = Membership.objects.get(
            organization=self.organization,
            user=self.owner,
        )
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        self.member_client = _csrf_client()
        _login(self.member_client, self.member.email, self.password)

    def test_owner_assigns_and_revokes_seeded_roles_with_immediate_revalidation(self) -> None:
        listed = self.owner_client.get(f"/api/v1/organizations/{self.organization.id}/roles")
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(
            {role["key"] for role in listed.json()["roles"]},
            {"owner", "builder", "manager", "employee", "auditor"},
        )

        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/{self.membership.id}/roles",
            {"roleKey": "builder"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        self.assertEqual(
            {role["key"] for role in assigned.json()["roles"]},
            {"builder", "employee"},
        )

        bind_tenant(self.organization)
        membership = Membership.objects.select_related("organization").get(pk=self.membership.pk)
        target = AuthorizationTarget(organization_id=self.organization.id)
        self.assertTrue(
            authorize(
                membership=membership,
                action="application.publish",
                target=target,
            ).allowed
        )
        denied_settings = self.member_client.patch(
            f"/api/v1/organizations/{self.organization.id}",
            {"name": "Still not owner"},
            format="json",
        )
        self.assertEqual(denied_settings.status_code, 403)

        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/{self.membership.id}/roles/builder"
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        self.assertEqual({role["key"] for role in revoked.json()["roles"]}, {"employee"})

        bind_tenant(self.organization)
        membership = Membership.objects.select_related("organization").get(pk=self.membership.pk)
        self.assertFalse(
            authorize(
                membership=membership,
                action="application.publish",
                target=target,
            ).allowed
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="organization.roles.assign",
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="organization.roles.revoke",
            ).exists()
        )

    def test_member_cannot_manage_roles_and_last_owner_role_stays(self) -> None:
        denied = self.member_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/{self.membership.id}/roles",
            {"roleKey": "auditor"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

        last_owner = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/{self.owner_membership.id}/roles/owner"
        )
        self.assertEqual(last_owner.status_code, 400, last_owner.content)
        bind_tenant(self.organization)
        self.assertTrue(
            RoleAssignment.objects.filter(
                membership=self.owner_membership,
                role__key="owner",
            ).exists()
        )

        bind_tenant(self.organization)
        self.membership.status = Membership.Status.REVOKED
        self.membership.save(update_fields=["status", "updated_at"])
        revoked_access = self.member_client.get(
            f"/api/v1/organizations/{self.organization.id}/members"
        )
        self.assertEqual(revoked_access.status_code, 404)
