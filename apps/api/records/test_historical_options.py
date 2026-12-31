from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from entities.models import Entity
from identity.models import User
from records.models import EntityRecord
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


class HistoricalOptionApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("hist-option-owner@example.com", self.password)
        self.builder = _activate_user("hist-option-builder@example.com", self.password)
        self.employee = _activate_user("hist-option-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Historical Option Org",
            slug="historical-option-org",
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
        attached = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(attached.status_code, 201, attached.content)
        self.entity_id = attached.json()["entity"]["id"]
        self.draft_revision = attached.json()["draftRevision"]

    def _fields_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/fields{suffix}"
        )

    def _add_field(self, payload: dict) -> dict:
        created = self.builder_client.post(
            self._fields_url(),
            {"expectedDraftRevision": self.draft_revision, **payload},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["field"]

    def _add_option(self, field_id: str, label: str) -> dict:
        created = self.builder_client.post(
            self._fields_url(f"/{field_id}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": label},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["option"]

    def test_renamed_and_archived_options_preserve_stored_record_values(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        department = self._add_field({"label": "Department", "fieldType": "dropdown"})
        operations = self._add_option(department["id"], "Operations")
        finance = self._add_option(department["id"], "Finance")
        published = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        bind_tenant(self.organization)
        schema_id = str(Entity.objects.get(pk=self.entity_id).active_version_id)
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": schema_id,
                "data": {title["id"]: "Paper", department["id"]: operations["id"]},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        record_version = created.json()["record"]["recordVersion"]

        renamed = self.builder_client.patch(
            self._fields_url(f"/{department['id']}/options/{operations['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Ops"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()["option"]["id"], operations["id"])
        self.draft_revision = renamed.json()["draftRevision"]
        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["data"][department["id"]], operations["id"])
        field_detail = self.builder_client.get(self._fields_url(f"/{department['id']}"))
        self.assertEqual(field_detail.status_code, 200, field_detail.content)
        labels = {item["id"]: item["label"] for item in field_detail.json()["field"]["options"]}
        self.assertEqual(labels[operations["id"]], "Ops")

        archived = self.builder_client.delete(
            self._fields_url(f"/{department['id']}/options/{operations['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.draft_revision = archived.json()["draftRevision"]
        still_readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(still_readable.status_code, 200, still_readable.content)
        self.assertEqual(
            still_readable.json()["record"]["data"][department["id"]],
            operations["id"],
        )
        rejected = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": schema_id,
                "data": {title["id"]: "New", department["id"]: operations["id"]},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(rejected.status_code, 400, rejected.content)
        patched = self.employee_client.patch(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}",
            {
                "schemaVersionId": schema_id,
                "expectedRecordVersion": record_version,
                "changes": {title["id"]: "Ink"},
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.assertEqual(patched.json()["record"]["data"][title["id"]], "Ink")
        self.assertEqual(patched.json()["record"]["data"][department["id"]], operations["id"])
        queried = self.employee_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/entities/"
                f"{self.entity_id}/records/query"
            ),
            {
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": department["id"]},
                    "right": {"type": "option", "value": operations["id"]},
                }
            },
            format="json",
        )
        self.assertEqual(queried.status_code, 200, queried.content)
        self.assertEqual(queried.json()["items"][0]["id"], record_id)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertEqual(stored.data[department["id"]], operations["id"])
        self.assertNotEqual(finance["id"], operations["id"])
