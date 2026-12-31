from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, NavigationItem
from audit.models import AuditEvent
from identity.models import User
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


class NavigationApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("nav-api-owner@example.com", self.password)
        self.builder = _activate_user("nav-api-builder@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Nav API Org",
            slug="nav-api-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.builder.email,
            role=Membership.Role.MEMBER,
        )
        self.builder_membership = accept_invitation(
            actor=self.builder,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/{self.builder_membership.id}/roles",
            {"roleKey": "builder"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        created = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            {"name": "Requests"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.application_id = created.json()["application"]["id"]
        self.other_owner = _activate_user("nav-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Nav API Other",
            slug="nav-api-other",
        )

    def _nav_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/navigation{suffix}"
        )

    def test_builder_manages_menu_items_order_and_entity_view_references(self) -> None:
        attached = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities",
            {"expectedDraftRevision": 1, "name": "Request"},
            format="json",
        )
        self.assertEqual(attached.status_code, 201, attached.content)
        entity_id = attached.json()["entity"]["id"]
        view_id = str(uuid4())
        first = self.builder_client.post(
            self._nav_url(),
            {
                "expectedDraftRevision": 2,
                "label": "Open requests",
                "targetEntityId": entity_id,
                "targetViewId": view_id,
            },
            format="json",
        )
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual(first.json()["item"]["sortOrder"], 0)
        self.assertEqual(first.json()["item"]["targetEntityId"], entity_id)
        self.assertEqual(first.json()["draftRevision"], 3)
        first_id = first.json()["item"]["id"]

        second = self.builder_client.post(
            self._nav_url(),
            {"expectedDraftRevision": 3, "label": "Closed requests"},
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.content)
        self.assertEqual(second.json()["item"]["sortOrder"], 1)
        second_id = second.json()["item"]["id"]

        listed = self.builder_client.get(self._nav_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(
            [item["label"] for item in listed.json()["items"]],
            ["Open requests", "Closed requests"],
        )

        reordered = self.builder_client.post(
            self._nav_url("/reorder"),
            {"expectedDraftRevision": 4, "itemIds": [second_id, first_id]},
            format="json",
        )
        self.assertEqual(reordered.status_code, 200, reordered.content)
        self.assertEqual(
            [item["id"] for item in reordered.json()["items"]],
            [second_id, first_id],
        )
        self.assertEqual([item["sortOrder"] for item in reordered.json()["items"]], [0, 1])

        updated = self.builder_client.patch(
            self._nav_url(f"/{first_id}"),
            {
                "expectedDraftRevision": 5,
                "label": "Requests",
                "targetEntityId": None,
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["item"]["label"], "Requests")
        self.assertIsNone(updated.json()["item"]["targetEntityId"])

        deleted = self.builder_client.delete(
            self._nav_url(f"/{second_id}"),
            {"expectedDraftRevision": 6},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        remaining = self.builder_client.get(self._nav_url())
        self.assertEqual([item["id"] for item in remaining.json()["items"]], [first_id])

        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.navigation.create",
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.navigation.reorder",
            ).exists()
        )
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(application.draft_revision, 7)
        self.assertEqual(NavigationItem.objects.filter(application=application).count(), 1)

    def test_owner_cannot_configure_navigation_and_foreign_ids_are_hidden(self) -> None:
        denied = self.owner_client.get(self._nav_url())
        self.assertEqual(denied.status_code, 403)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/{self.application_id}/navigation"
        )
        self.assertEqual(foreign.status_code, 404)
        missing = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/{uuid4()}/navigation"
        )
        self.assertEqual(missing.status_code, 404)

    def test_stale_revision_duplicate_order_and_incomplete_reorder_are_rejected(self) -> None:
        created = self.builder_client.post(
            self._nav_url(),
            {"expectedDraftRevision": 1, "label": "Home", "sortOrder": 4},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        stale = self.builder_client.post(
            self._nav_url(),
            {"expectedDraftRevision": 1, "label": "Later"},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")
        duplicate = self.builder_client.post(
            self._nav_url(),
            {"expectedDraftRevision": 2, "label": "Clash", "sortOrder": 4},
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")
        incomplete = self.builder_client.post(
            self._nav_url("/reorder"),
            {"expectedDraftRevision": 2, "itemIds": []},
            format="json",
        )
        self.assertEqual(incomplete.status_code, 400, incomplete.content)
        bind_tenant(self.organization)
        self.assertEqual(
            NavigationItem.objects.filter(application_id=self.application_id).count(),
            1,
        )
