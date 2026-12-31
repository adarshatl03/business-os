from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from audit.models import AuditEvent
from entities.models import Entity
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


class EntityAttachApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("entity-api-owner@example.com", self.password)
        self.builder = _activate_user("entity-api-builder@example.com", self.password)
        self.employee = _activate_user("entity-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Entity API Org",
            slug="entity-api-org",
        )
        bind_tenant(self.organization)
        for user in (self.builder, self.employee):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            membership = accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            if user == self.builder:
                self.builder_membership = membership
            bind_tenant(self.organization)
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
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        created = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            {"name": "Requests"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.application_id = created.json()["application"]["id"]
        self.other_owner = _activate_user("entity-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Entity API Other",
            slug="entity-api-other",
        )

    def _entities_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities{suffix}"
        )

    def test_builder_attaches_lists_updates_and_detaches_entity(self) -> None:
        created = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 1, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        entity = created.json()["entity"]
        self.assertEqual(entity["alias"], "purchase-request")
        self.assertEqual(entity["status"], "active")
        self.assertEqual(created.json()["draftRevision"], 2)
        entity_id = entity["id"]

        listed = self.builder_client.get(self._entities_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(len(listed.json()["entities"]), 1)

        detail = self.builder_client.get(self._entities_url(f"/{entity_id}"))
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.json()["entity"]["name"], "Purchase request")

        updated = self.builder_client.patch(
            self._entities_url(f"/{entity_id}"),
            {"expectedDraftRevision": 2, "name": "Request"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["entity"]["name"], "Request")
        self.assertEqual(updated.json()["entity"]["alias"], "purchase-request")
        self.assertEqual(updated.json()["draftRevision"], 3)

        dependencies = self.builder_client.get(self._entities_url(f"/{entity_id}/dependencies"))
        self.assertEqual(dependencies.status_code, 200, dependencies.content)
        self.assertTrue(dependencies.json()["canDetach"])
        self.assertEqual(dependencies.json()["navigationItems"], [])

        detached = self.builder_client.delete(
            self._entities_url(f"/{entity_id}"),
            {"expectedDraftRevision": 3},
            format="json",
        )
        self.assertEqual(detached.status_code, 200, detached.content)
        self.assertEqual(detached.json()["draftRevision"], 4)
        missing = self.builder_client.get(self._entities_url(f"/{entity_id}"))
        self.assertEqual(missing.status_code, 404)
        listed_after = self.builder_client.get(self._entities_url())
        self.assertEqual(listed_after.json()["entities"], [])

        bind_tenant(self.organization)
        stored = Entity.objects.get(pk=entity_id)
        self.assertEqual(stored.status, Entity.Status.ARCHIVED)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.entity.attach",
                target_id=entity_id,
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.entity.detach",
                target_id=entity_id,
            ).exists()
        )

    def test_navigation_reference_blocks_detach_and_unknown_entity_is_rejected(self) -> None:
        created = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 1, "name": "Request", "alias": "request"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        entity_id = created.json()["entity"]["id"]
        nav = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/navigation",
            {
                "expectedDraftRevision": 2,
                "label": "Open requests",
                "targetEntityId": entity_id,
            },
            format="json",
        )
        self.assertEqual(nav.status_code, 201, nav.content)
        blocked = self.builder_client.delete(
            self._entities_url(f"/{entity_id}"),
            {"expectedDraftRevision": 3},
            format="json",
        )
        self.assertEqual(blocked.status_code, 409, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "DEPENDENCY_EXISTS")
        dependencies = self.builder_client.get(self._entities_url(f"/{entity_id}/dependencies"))
        self.assertEqual(dependencies.status_code, 200, dependencies.content)
        self.assertFalse(dependencies.json()["canDetach"])
        self.assertEqual(len(dependencies.json()["navigationItems"]), 1)

        unknown = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/navigation",
            {
                "expectedDraftRevision": 3,
                "label": "Missing",
                "targetEntityId": str(uuid4()),
            },
            format="json",
        )
        self.assertEqual(unknown.status_code, 400, unknown.content)
        bind_tenant(self.organization)
        self.assertEqual(Entity.objects.get(pk=entity_id).status, Entity.Status.ACTIVE)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(application.draft_revision, 3)

    def test_duplicate_alias_stale_revision_and_archived_alias_are_rejected(self) -> None:
        first = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 1, "name": "Request", "alias": "request"},
            format="json",
        )
        self.assertEqual(first.status_code, 201, first.content)
        duplicate = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 2, "name": "Other", "alias": "request"},
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")
        stale = self.builder_client.patch(
            self._entities_url(f"/{first.json()['entity']['id']}"),
            {"expectedDraftRevision": 1, "name": "Stale"},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")
        detached = self.builder_client.delete(
            self._entities_url(f"/{first.json()['entity']['id']}"),
            {"expectedDraftRevision": 2},
            format="json",
        )
        self.assertEqual(detached.status_code, 200, detached.content)
        reused = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 3, "name": "Replacement", "alias": "request"},
            format="json",
        )
        self.assertEqual(reused.status_code, 409, reused.content)
        self.assertEqual(reused.json()["error"]["code"], "UNIQUE_CONFLICT")

    def test_owner_employee_foreign_and_closed_writes_are_rejected(self) -> None:
        created = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 1, "name": "Request"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        entity_id = created.json()["entity"]["id"]
        owner_denied = self.owner_client.get(self._entities_url())
        self.assertEqual(owner_denied.status_code, 403)
        employee_denied = self.employee_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 2, "name": "Nope"},
            format="json",
        )
        self.assertEqual(employee_denied.status_code, 403)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/{self.application_id}/entities"
        )
        self.assertEqual(foreign.status_code, 404)
        missing = self.builder_client.get(self._entities_url(f"/{uuid4()}"))
        self.assertEqual(missing.status_code, 404)
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200, closed.content)
        listed = self.builder_client.get(self._entities_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        denied = self.builder_client.patch(
            self._entities_url(f"/{entity_id}"),
            {"expectedDraftRevision": 2, "name": "Closed"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403, denied.content)
