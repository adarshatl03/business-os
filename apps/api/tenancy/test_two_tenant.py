from uuid import uuid4

from django.core.cache import cache
from django.db import transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from tenancy.db_roles import grant_runtime_on_current_database, runtime_connect
from tenancy.models import Invitation, Membership, OrganizationDeletionRequest, Workspace
from tenancy.scope import tenant_cache_key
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


class TwoTenantApiIsolationTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner_a = _activate_user("tenant-a@example.com", self.password)
        self.owner_b = _activate_user("tenant-b@example.com", self.password)
        self.client_a = _csrf_client()
        self.client_b = _csrf_client()
        _login(self.client_a, self.owner_a.email, self.password)
        _login(self.client_b, self.owner_b.email, self.password)
        created_a = self.client_a.post(
            "/api/v1/organizations",
            {"name": "Shared Label", "slug": "tenant-a-org"},
            format="json",
        )
        created_b = self.client_b.post(
            "/api/v1/organizations",
            {"name": "Shared Label", "slug": "tenant-b-org"},
            format="json",
        )
        self.assertEqual(created_a.status_code, 201)
        self.assertEqual(created_b.status_code, 201)
        self.org_a = created_a.json()["organization"]["id"]
        self.org_b = created_b.json()["organization"]["id"]
        invited_b = self.client_b.post(
            f"/api/v1/organizations/{self.org_b}/invitations",
            {"email": "invitee-b@example.com"},
            format="json",
        )
        self.assertEqual(invited_b.status_code, 201)
        self.invitation_b = invited_b.json()["invitation"]["id"]
        bind_tenant(self.org_b)
        self.membership_b = Membership.objects.get(organization_id=self.org_b, user=self.owner_b)

    def test_direct_and_guessed_ids_lists_and_members_stay_inside_tenant(self) -> None:
        foreign = self.client_a.get(f"/api/v1/organizations/{self.org_b}")
        guessed = self.client_a.get(f"/api/v1/organizations/{uuid4()}")
        listed = self.client_a.get("/api/v1/organizations")
        members = self.client_a.get(f"/api/v1/organizations/{self.org_b}/members")
        invitations = self.client_a.get(f"/api/v1/organizations/{self.org_b}/invitations")
        listed_invitations = self.client_a.get(f"/api/v1/organizations/{self.org_a}/invitations")
        own_members = self.client_a.get(f"/api/v1/organizations/{self.org_a}/members")
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(guessed.status_code, 404)
        self.assertEqual(members.status_code, 404)
        self.assertEqual(invitations.status_code, 404)
        self.assertEqual(listed_invitations.status_code, 200)
        self.assertEqual(listed_invitations.json()["invitations"], [])
        self.assertNotIn("invitee-b@example.com", listed_invitations.content.decode())
        self.assertNotIn(self.invitation_b, listed_invitations.content.decode())
        self.assertEqual(own_members.status_code, 200)
        self.assertEqual(
            [item["email"] for item in own_members.json()["members"]],
            ["tenant-a@example.com"],
        )
        self.assertNotIn("tenant-b@example.com", own_members.content.decode())
        self.assertNotIn("invitee-b@example.com", own_members.content.decode())
        self.assertEqual(
            [item["id"] for item in listed.json()["organizations"]],
            [self.org_a],
        )
        self.assertEqual(
            [item["name"] for item in listed.json()["organizations"]],
            ["Shared Label"],
        )
        bind_tenant(self.org_b)
        self.assertEqual(
            Membership.objects.filter(organization_id=self.org_b, user=self.owner_a).count(),
            0,
        )

    def test_foreign_writes_and_nested_ids_are_hidden(self) -> None:
        patch = self.client_a.patch(
            f"/api/v1/organizations/{self.org_b}",
            {"name": "Hijacked"},
            format="json",
        )
        invite = self.client_a.post(
            f"/api/v1/organizations/{self.org_b}/invitations",
            {"email": "stolen@example.com"},
            format="json",
        )
        switch = self.client_a.post(f"/api/v1/organizations/{self.org_b}/switch")
        close = self.client_a.post(
            f"/api/v1/organizations/{self.org_b}/close",
            {"password": self.password},
            format="json",
        )
        reopen = self.client_a.post(
            f"/api/v1/organizations/{self.org_b}/reopen",
            {"password": self.password},
            format="json",
        )
        transfer = self.client_a.post(
            f"/api/v1/organizations/{self.org_b}/transfer-owner",
            {"membershipId": str(self.membership_b.id), "password": self.password},
            format="json",
        )
        revoke = self.client_a.post(
            f"/api/v1/organizations/{self.org_b}/invitations/{self.invitation_b}/revoke"
        )
        mixed_member = self.client_a.patch(
            f"/api/v1/organizations/{self.org_a}/members/{self.membership_b.id}",
            {"role": "member"},
            format="json",
        )
        mixed_revoke = self.client_a.delete(
            f"/api/v1/organizations/{self.org_a}/members/{self.membership_b.id}",
        )
        foreign_revoke = self.client_a.delete(
            f"/api/v1/organizations/{self.org_b}/members/{self.membership_b.id}",
        )
        mixed_invite = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/invitations/{self.invitation_b}/revoke"
        )
        switched = self.client_a.post(f"/api/v1/organizations/{self.org_a}/switch")
        header_mismatch = self.client_a.get(
            "/api/v1/organizations/current",
            HTTP_X_ORGANIZATION_ID=self.org_b,
        )
        self.assertEqual(patch.status_code, 404)
        self.assertEqual(invite.status_code, 404)
        self.assertEqual(switch.status_code, 404)
        self.assertEqual(close.status_code, 404)
        self.assertEqual(reopen.status_code, 404)
        self.assertEqual(transfer.status_code, 404)
        self.assertEqual(revoke.status_code, 404)
        self.assertEqual(mixed_member.status_code, 400)
        self.assertEqual(mixed_revoke.status_code, 400)
        self.assertEqual(foreign_revoke.status_code, 404)
        self.assertEqual(mixed_invite.status_code, 400)
        self.assertNotIn(self.org_b, mixed_member.content.decode())
        self.assertNotIn("invitee-b@example.com", mixed_invite.content.decode())
        self.assertEqual(switched.status_code, 200)
        self.assertEqual(header_mismatch.status_code, 400)
        self.assertEqual(header_mismatch.json()["error"]["code"], "TENANT_CONTEXT_INVALID")
        bind_tenant(self.org_b)
        self.assertEqual(
            Invitation.objects.get(pk=self.invitation_b).status,
            Invitation.Status.PENDING,
        )
        remaining = Membership.objects.get(pk=self.membership_b.id)
        self.assertEqual(remaining.role, Membership.Role.OWNER)
        self.assertEqual(remaining.status, Membership.Status.ACTIVE)

    def test_foreign_and_guessed_invitation_accept_does_not_join_the_other_tenant(
        self,
    ) -> None:
        guessed = self.client_a.post(
            f"/api/v1/invitations/{uuid4()}/accept",
            {"token": "not-a-real-token"},
            format="json",
        )
        foreign = self.client_a.post(
            f"/api/v1/invitations/{self.invitation_b}/accept",
            {"token": "not-a-real-token"},
            format="json",
        )
        self.assertEqual(guessed.status_code, 400)
        self.assertEqual(foreign.status_code, 400)
        self.assertNotIn(self.org_b, guessed.content.decode())
        self.assertNotIn(self.org_b, foreign.content.decode())
        self.assertNotIn("invitee-b@example.com", foreign.content.decode())
        self.assertNotIn("tenant-b-org", foreign.content.decode())
        bind_tenant(self.org_b)
        self.assertEqual(
            Invitation.objects.get(pk=self.invitation_b).status,
            Invitation.Status.PENDING,
        )
        self.assertEqual(
            Membership.objects.filter(organization_id=self.org_b, user=self.owner_a).count(),
            0,
        )

    def test_sequential_tenant_requests_do_not_reuse_previous_context(self) -> None:
        first = self.client_a.get(f"/api/v1/organizations/{self.org_a}")
        second = self.client_b.get(f"/api/v1/organizations/{self.org_b}")
        leak = self.client_a.get(f"/api/v1/organizations/{self.org_b}")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["organization"]["id"], self.org_a)
        self.assertEqual(second.json()["organization"]["id"], self.org_b)
        self.assertEqual(leak.status_code, 404)

    def test_cache_keys_do_not_collide_across_tenants(self) -> None:
        cache.set(tenant_cache_key(self.org_a, "fixture", "label"), "tenant-a", timeout=60)
        cache.set(tenant_cache_key(self.org_b, "fixture", "label"), "tenant-b", timeout=60)
        self.assertEqual(cache.get(tenant_cache_key(self.org_a, "fixture", "label")), "tenant-a")
        self.assertEqual(cache.get(tenant_cache_key(self.org_b, "fixture", "label")), "tenant-b")

    @override_settings(TENANCY_INVITE_EMAIL_LIMIT=1, TENANCY_INVITE_IP_LIMIT=50)
    def test_invite_throttle_cache_is_not_shared_across_tenants(self) -> None:
        first_a = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/invitations",
            {"email": "shared-invitee@example.com"},
            format="json",
        )
        second_a = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/invitations",
            {"email": "shared-invitee@example.com"},
            format="json",
        )
        first_b = self.client_b.post(
            f"/api/v1/organizations/{self.org_b}/invitations",
            {"email": "shared-invitee@example.com"},
            format="json",
        )
        self.assertEqual(first_a.status_code, 201)
        self.assertEqual(second_a.status_code, 429)
        self.assertEqual(first_b.status_code, 201)

    def test_tenant_export_contains_only_the_requested_organization(self) -> None:
        invited_a = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/invitations",
            {"email": "invitee-a@example.com"},
            format="json",
        )
        self.assertEqual(invited_a.status_code, 201)
        exported_a = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/export",
            {"password": self.password},
            format="json",
        )
        foreign = self.client_a.post(
            f"/api/v1/organizations/{self.org_b}/export",
            {"password": self.password},
            format="json",
        )
        guessed = self.client_a.post(
            f"/api/v1/organizations/{uuid4()}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(exported_a.status_code, 200)
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(guessed.status_code, 404)
        payload = exported_a.json()
        self.assertEqual(payload["organization"]["id"], self.org_a)
        self.assertEqual(
            [member["email"] for member in payload["members"]],
            ["tenant-a@example.com"],
        )
        self.assertEqual(
            [invitation["email"] for invitation in payload["invitations"]],
            ["invitee-a@example.com"],
        )
        encoded = exported_a.content.decode()
        self.assertNotIn("tenant-b@example.com", encoded)
        self.assertNotIn("invitee-b@example.com", encoded)
        self.assertNotIn("token", encoded.lower())
        self.assertNotIn("digest", encoded.lower())

    def test_deletion_requests_stay_inside_the_requested_organization(self) -> None:
        closed_a = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/close",
            {"password": self.password},
            format="json",
        )
        closed_b = self.client_b.post(
            f"/api/v1/organizations/{self.org_b}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed_a.status_code, 200)
        self.assertEqual(closed_b.status_code, 200)
        exported_a = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/export",
            {"password": self.password},
            format="json",
        )
        exported_b = self.client_b.post(
            f"/api/v1/organizations/{self.org_b}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(exported_a.status_code, 200)
        self.assertEqual(exported_b.status_code, 200)
        created_a = self.client_a.post(
            f"/api/v1/organizations/{self.org_a}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        foreign = self.client_a.post(
            f"/api/v1/organizations/{self.org_b}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        guessed = self.client_a.post(
            f"/api/v1/organizations/{uuid4()}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(created_a.status_code, 201)
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(guessed.status_code, 404)
        request_a = created_a.json()["deletionRequest"]["id"]
        detail_a = self.client_a.get(f"/api/v1/organizations/{self.org_a}")
        detail_b = self.client_b.get(f"/api/v1/organizations/{self.org_b}")
        self.assertEqual(detail_a.json()["organization"]["pendingDeletionRequestId"], request_a)
        self.assertIsNone(detail_b.json()["organization"]["pendingDeletionRequestId"])
        listed_a = self.client_a.get("/api/v1/organizations")
        listed_b = self.client_b.get("/api/v1/organizations")
        self.assertEqual(
            listed_a.json()["organizations"][0]["pendingDeletionRequestId"],
            request_a,
        )
        self.assertIsNone(listed_b.json()["organizations"][0]["pendingDeletionRequestId"])
        self.assertNotIn(request_a, detail_b.content.decode())
        self.assertNotIn(request_a, listed_b.content.decode())
        self.assertNotIn("tenant-b@example.com", created_a.content.decode())


class TwoTenantJoinIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner_a = _activate_user("join-a@example.com", self.password)
        self.owner_b = _activate_user("join-b@example.com", self.password)
        client_a = _csrf_client()
        client_b = _csrf_client()
        _login(client_a, self.owner_a.email, self.password)
        _login(client_b, self.owner_b.email, self.password)
        created_a = client_a.post(
            "/api/v1/organizations",
            {"name": "Join A", "slug": "join-tenant-a"},
            format="json",
        )
        created_b = client_b.post(
            "/api/v1/organizations",
            {"name": "Join B", "slug": "join-tenant-b"},
            format="json",
        )
        self.assertEqual(created_a.status_code, 201)
        self.assertEqual(created_b.status_code, 201)
        self.org_a = created_a.json()["organization"]["id"]
        self.org_b = created_b.json()["organization"]["id"]
        invited_b = client_b.post(
            f"/api/v1/organizations/{self.org_b}/invitations",
            {"email": "join-invitee-b@example.com"},
            format="json",
        )
        self.assertEqual(invited_b.status_code, 201)
        with transaction.atomic():
            bind_tenant(self.org_a)
            OrganizationDeletionRequest.objects.create(
                organization_id=self.org_a,
                requested_by=self.owner_a,
            )
        with transaction.atomic():
            bind_tenant(self.org_b)
            OrganizationDeletionRequest.objects.create(
                organization_id=self.org_b,
                requested_by=self.owner_b,
            )

    def test_runtime_joins_cannot_cross_tenant_workspace_member_or_invitation_rows(
        self,
    ) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [self.org_a])
                cursor.execute(
                    """
                    SELECT w.organization_id, m.organization_id
                    FROM tenancy_workspace w
                    JOIN tenancy_membership m
                      ON m.organization_id = w.organization_id
                    """
                )
                workspace_member_orgs = {(str(row[0]), str(row[1])) for row in cursor.fetchall()}
                cursor.execute(
                    """
                    SELECT i.organization_id
                    FROM tenancy_invitation i
                    JOIN tenancy_organization o
                      ON o.id = i.organization_id
                    """
                )
                invitation_orgs = {str(row[0]) for row in cursor.fetchall()}
                cursor.execute(
                    """
                    SELECT d.organization_id
                    FROM tenancy_organizationdeletionrequest d
                    JOIN tenancy_organization o
                      ON o.id = d.organization_id
                    """
                )
                deletion_orgs = {str(row[0]) for row in cursor.fetchall()}
                cursor.execute(
                    """
                    SELECT count(*)
                    FROM tenancy_membership m
                    JOIN tenancy_workspace w
                      ON w.organization_id = m.organization_id
                    WHERE m.organization_id = %s
                    """,
                    [self.org_b],
                )
                foreign_join_count = cursor.fetchone()[0]
                cursor.execute("COMMIT")
        self.assertEqual(workspace_member_orgs, {(self.org_a, self.org_a)})
        self.assertEqual(invitation_orgs, set())
        self.assertEqual(deletion_orgs, {self.org_a})
        self.assertEqual(foreign_join_count, 0)
        with transaction.atomic():
            bind_tenant(self.org_a)
            self.assertEqual(Workspace.objects.filter(organization_id=self.org_b).count(), 0)
        with transaction.atomic():
            bind_tenant(self.org_b)
            self.assertEqual(Workspace.objects.filter(organization_id=self.org_a).count(), 0)
            self.assertEqual(Invitation.objects.filter(organization_id=self.org_b).count(), 1)
