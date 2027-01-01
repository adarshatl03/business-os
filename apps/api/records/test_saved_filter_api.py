from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
from records.models import SavedFilter
from tenancy.models import Membership, Workspace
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


class SavedFilterApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("saved-filter-api-owner@example.com", self.password)
        self.employee = _activate_user("saved-filter-api-employee@example.com", self.password)
        self.peer = _activate_user("saved-filter-api-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Saved Filter API Org",
            slug="saved-filter-api-org",
        )
        bind_tenant(self.organization)
        for user in (self.employee, self.peer):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.title)
        seed_default_field_permissions(organization=self.organization, field=self.salary)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.salary.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:saved-filter-api-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.entity.active_version = self.schema_version
        self.entity.save(update_fields=["active_version", "updated_at"])
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.peer_client = _csrf_client()
        _login(self.peer_client, self.peer.email, self.password)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        self.other_owner = _activate_user("saved-filter-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Saved Filter API Other",
            slug="saved-filter-api-other",
        )
        bind_tenant(self.organization)

    def _query(self) -> dict:
        return {
            "filter": {
                "op": "eq",
                "left": {"fieldId": str(self.title.id)},
                "right": {"type": "text", "value": "Paper"},
            }
        }

    def _collection_url(self, organization_id=None, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/saved-filters"
        )

    def test_saved_filters_are_owner_scoped_and_reject_stale_fields(self) -> None:
        created = self.employee_client.post(
            self._collection_url(),
            {"name": "Open paper", "query": self._query()},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        filter_id = created.json()["savedFilter"]["id"]
        listed = self.employee_client.get(self._collection_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual([item["id"] for item in listed.json()["items"]], [filter_id])
        peer_list = self.peer_client.get(self._collection_url())
        self.assertEqual(peer_list.status_code, 200, peer_list.content)
        self.assertEqual(peer_list.json()["items"], [])
        peer_get = self.peer_client.get(
            f"/api/v1/organizations/{self.organization.id}/saved-filters/{filter_id}"
        )
        self.assertEqual(peer_get.status_code, 404, peer_get.content)
        owner_denied = self.owner_client.get(self._collection_url())
        self.assertEqual(owner_denied.status_code, 403, owner_denied.content)
        hidden = self.employee_client.post(
            self._collection_url(),
            {
                "name": "Hidden salary",
                "query": {
                    "filter": {
                        "op": "eq",
                        "left": {"fieldId": str(self.salary.id)},
                        "right": {"type": "text", "value": "secret"},
                    }
                },
            },
            format="json",
        )
        self.assertEqual(hidden.status_code, 400, hidden.content)
        self.assertNotIn(str(self.salary.id), hidden.content.decode())
        foreign = self.employee_client.get(self._collection_url(organization_id=self.other_org.id))
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient(enforce_csrf_checks=True)
        denied = anonymous.post(
            self._collection_url(),
            {"name": "Anon", "query": self._query()},
            format="json",
        )
        self.assertEqual(denied.status_code, 401, denied.content)
        missing_csrf = _csrf_client()
        _login(missing_csrf, self.employee.email, self.password)
        missing_csrf.credentials()
        csrf_denied = missing_csrf.post(
            self._collection_url(),
            {"name": "No CSRF", "query": self._query()},
            format="json",
        )
        self.assertEqual(csrf_denied.status_code, 403, csrf_denied.content)

        bind_tenant(self.organization)
        self.title.status = EntityField.Status.ARCHIVED
        self.title.save(update_fields=["status", "updated_at"])
        stale = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/saved-filters/{filter_id}"
        )
        self.assertEqual(stale.status_code, 400, stale.content)
        self.assertNotIn(str(self.title.id), stale.content.decode())
        deleted = self.employee_client.delete(
            f"/api/v1/organizations/{self.organization.id}/saved-filters/{filter_id}"
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        bind_tenant(self.organization)
        self.assertFalse(SavedFilter.objects.filter(pk=filter_id).exists())
