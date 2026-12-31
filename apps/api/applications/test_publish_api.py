from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.db import connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, ApplicationVersion
from audit.models import AuditEvent
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.models import FieldPermission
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


class ApplicationPublishApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("publish-api-owner@example.com", self.password)
        self.builder = _activate_user("publish-api-builder@example.com", self.password)
        self.employee = _activate_user("publish-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Publish API Org",
            slug="publish-api-org",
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
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.builder_membership.id}/roles",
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
        self.draft_revision = created.json()["application"]["draftRevision"]
        self.other_owner = _activate_user("publish-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Publish API Other",
            slug="publish-api-other",
        )

    def _publish_url(self, application_id: str | None = None, organization_id=None) -> str:
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/applications/"
            f"{application_id or self.application_id}/publish"
        )

    def _attach_entity(self) -> dict:
        created = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["entity"]

    def _add_field(self, entity_id: str, label: str) -> dict:
        created = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": label,
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["field"]

    def test_valid_draft_publishes_immutable_snapshot(self) -> None:
        entity = self._attach_entity()
        field = self._add_field(entity["id"], "Title")
        nav = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Requests",
                "targetEntityId": entity["id"],
            },
            format="json",
        )
        self.assertEqual(nav.status_code, 201, nav.content)
        self.draft_revision = nav.json()["draftRevision"]
        published = self.builder_client.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        payload = published.json()
        self.assertEqual(payload["application"]["status"], "published")
        self.assertEqual(payload["version"]["sequence"], 1)
        self.assertEqual(payload["version"]["sourceDraftRevision"], self.draft_revision)
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        version = ApplicationVersion.objects.get(pk=payload["version"]["id"])
        self.assertEqual(application.active_version_id, version.id)
        self.assertEqual(version.manifest["entityVersions"][0]["entityId"], entity["id"])
        self.assertEqual(version.manifest["navigation"][0]["entityId"], entity["id"])
        self.assertEqual(version.manifest["formVersions"], [])
        entity_row = Entity.objects.get(pk=entity["id"])
        self.assertIsNotNone(entity_row.active_version_id)
        schema = EntityVersion.objects.get(pk=entity_row.active_version_id)
        self.assertEqual(schema.schema["fields"][0]["id"], field["id"])
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.publish",
                target_id=application.id,
            ).exists()
        )
        replay = self.builder_client.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(replay.status_code, 200, replay.content)
        self.assertEqual(replay.json()["version"]["id"], payload["version"]["id"])
        bind_tenant(self.organization)
        self.assertEqual(
            ApplicationVersion.objects.filter(application_id=self.application_id).count(),
            1,
        )
        updated = self.builder_client.patch(
            f"/api/v1/organizations/{self.organization.id}/applications/{self.application_id}",
            {"expectedDraftRevision": self.draft_revision, "name": "Requests live"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        bind_tenant(self.organization)
        version.refresh_from_db()
        self.assertEqual(version.manifest["navigation"][0]["label"], "Requests")
        application.refresh_from_db()
        self.assertEqual(application.name, "Requests live")
        self.assertEqual(application.active_version_id, version.id)

    def test_invalid_stale_and_view_drafts_cannot_publish(self) -> None:
        entity = self._attach_entity()
        title = self._add_field(entity["id"], "Title")
        amount = self._add_field(entity["id"], "Amount")
        bind_tenant(self.organization)
        EntityField.objects.filter(pk=title["id"]).update(
            validation=[
                {
                    "kind": "visibleWhen",
                    "condition": {
                        "formatVersion": 1,
                        "expression": {
                            "op": "eq",
                            "left": {"fieldId": amount["id"]},
                            "right": {"type": "text", "value": "show"},
                        },
                    },
                }
            ]
        )
        EntityField.objects.filter(pk=amount["id"]).update(
            validation=[
                {
                    "kind": "visibleWhen",
                    "condition": {
                        "formatVersion": 1,
                        "expression": {
                            "op": "eq",
                            "left": {"fieldId": title["id"]},
                            "right": {"type": "text", "value": "show"},
                        },
                    },
                }
            ]
        )
        invalid = self.builder_client.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400, invalid.content)
        self.assertEqual(invalid.json()["error"]["code"], "DRAFT_INVALID")
        self.assertIn(
            "RECURSIVE_RULES",
            {issue["code"] for issue in invalid.json()["error"]["issues"]},
        )
        bind_tenant(self.organization)
        self.assertEqual(
            ApplicationVersion.objects.filter(application_id=self.application_id).count(),
            0,
        )
        EntityField.objects.filter(pk__in=[title["id"], amount["id"]]).update(validation=[])
        FieldPermission.objects.filter(field_id=title["id"]).delete()
        missing_permissions = self.builder_client.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(missing_permissions.status_code, 400, missing_permissions.content)
        nav = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Requests",
                "targetEntityId": entity["id"],
                "targetViewId": str(uuid4()),
            },
            format="json",
        )
        self.assertEqual(nav.status_code, 201, nav.content)
        self.draft_revision = nav.json()["draftRevision"]
        view_blocked = self.builder_client.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(view_blocked.status_code, 400, view_blocked.content)
        stale = self.builder_client.post(
            self._publish_url(),
            {"expectedDraftRevision": 1},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")

    def test_publish_requires_publish_grant_and_hides_foreign_applications(self) -> None:
        employee = self.employee_client.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(owner.status_code, 403, owner.content)
        missing = self.builder_client.post(
            self._publish_url(application_id=str(uuid4())),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.post(
            self._publish_url(organization_id=self.other_org.id),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(anonymous.status_code, 401, anonymous.content)
        bare = _csrf_client()
        _login(bare, self.builder.email, self.password)
        bare.credentials()
        csrf_denied = bare.post(
            self._publish_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(csrf_denied.status_code, 403, csrf_denied.content)


class ApplicationPublishConcurrencyTests(TransactionTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("publish-race-owner@example.com", self.password)
        self.builder = _activate_user("publish-race-builder@example.com", self.password)
        with transaction.atomic():
            self.organization = provision_organization(
                actor=self.owner,
                name="Publish Race Org",
                slug="publish-race-org",
            )
            bind_tenant(self.organization)
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=self.builder.email,
                role=Membership.Role.MEMBER,
            )
            membership = accept_invitation(
                actor=self.builder,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            bind_tenant(self.organization)
            owner_client = _csrf_client()
            _login(owner_client, self.owner.email, self.password)
            assigned = owner_client.post(
                f"/api/v1/organizations/{self.organization.id}/members/{membership.id}/roles",
                {"roleKey": "builder"},
                format="json",
            )
            self.assertEqual(assigned.status_code, 200, assigned.content)
            builder_client = _csrf_client()
            _login(builder_client, self.builder.email, self.password)
            created = builder_client.post(
                f"/api/v1/organizations/{self.organization.id}/applications",
                {"name": "Requests"},
                format="json",
            )
            self.assertEqual(created.status_code, 201, created.content)
            self.application_id = created.json()["application"]["id"]
            self.draft_revision = created.json()["application"]["draftRevision"]

    def test_concurrent_publish_creates_one_version(self) -> None:
        def _publish() -> tuple[int, str]:
            try:
                client = _csrf_client()
                _login(client, self.builder.email, self.password)
                response = client.post(
                    (
                        f"/api/v1/organizations/{self.organization.id}/applications/"
                        f"{self.application_id}/publish"
                    ),
                    {"expectedDraftRevision": self.draft_revision},
                    format="json",
                )
                version_id = ""
                if response.status_code == 200:
                    version_id = response.json()["version"]["id"]
                return response.status_code, version_id
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _index: _publish(), range(2)))

        statuses = [status for status, _version_id in results]
        self.assertEqual(statuses, [200, 200])
        version_ids = {version_id for _status, version_id in results}
        self.assertEqual(len(version_ids), 1)
        with transaction.atomic():
            bind_tenant(self.organization)
            self.assertEqual(
                ApplicationVersion.objects.filter(application_id=self.application_id).count(),
                1,
            )
            application = Application.objects.get(pk=self.application_id)
            self.assertEqual(str(application.active_version_id), next(iter(version_ids)))
