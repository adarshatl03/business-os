import json
from pathlib import Path
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from entities.models import Entity, EntityVersion
from identity.models import User
from records.models import EntityRecord
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "field-alias-policy.v1.json"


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


class FieldAliasPolicyFixtureTests(SimpleTestCase):
    def test_shared_fixture_keeps_aliases_immutable(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertFalse(fixture["aliasMutable"])
        self.assertTrue(fixture["labelDisplayOnly"])
        self.assertEqual(fixture["recordKey"], "fieldId")


class FieldRenameApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("field-rename-owner@example.com", self.password)
        self.builder = _activate_user("field-rename-builder@example.com", self.password)
        self.employee = _activate_user("field-rename-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Field Rename Org",
            slug="field-rename-org",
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

    def _add_field(self, label: str, field_type: str = "text", **extra: object) -> dict:
        payload = {
            "expectedDraftRevision": self.draft_revision,
            "label": label,
            "fieldType": field_type,
            **extra,
        }
        created = self.builder_client.post(self._fields_url(), payload, format="json")
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["field"]

    def _publish(self) -> str:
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
        return str(Entity.objects.get(pk=self.entity_id).active_version_id)

    def test_label_rename_preserves_stored_values_and_published_snapshot(self) -> None:
        title = self._add_field("Title", required=True, searchable=True)
        amount = self._add_field("Amount", "currency")
        patched = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "validation": [
                    {
                        "kind": "requiredWhen",
                        "condition": {
                            "formatVersion": 1,
                            "expression": {
                                "op": "gt",
                                "left": {"fieldId": amount["id"]},
                                "right": {"type": "currency", "value": "0.00"},
                            },
                        },
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.draft_revision = patched.json()["draftRevision"]
        schema_id = self._publish()
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": schema_id,
                "data": {title["id"]: "Paper", amount["id"]: "12.50"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        first_schema = EntityVersion.objects.get(pk=schema_id)
        first_checksum = first_schema.checksum
        first_labels = {item["id"]: item["label"] for item in first_schema.schema["fields"]}
        self.assertEqual(first_labels[title["id"]], "Title")

        renamed = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Request title"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()["field"]["id"], title["id"])
        self.assertEqual(renamed.json()["field"]["alias"], title["alias"])
        self.assertEqual(renamed.json()["field"]["fieldType"], "text")
        self.assertEqual(renamed.json()["field"]["label"], "Request title")
        self.draft_revision = renamed.json()["draftRevision"]

        alias_change = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "alias": "request-title"},
            format="json",
        )
        self.assertEqual(alias_change.status_code, 400, alias_change.content)

        preview = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/preview"
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_labels = {
            item["id"]: item["label"] for item in preview.json()["entities"][0]["fields"]
        }
        self.assertEqual(preview_labels[title["id"]], "Request title")

        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["data"][title["id"]], "Paper")
        self.assertNotIn("Title", readable.json()["record"]["data"])
        self.assertNotIn("Request title", readable.json()["record"]["data"])

        queried = self.employee_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/entities/"
                f"{self.entity_id}/records/query"
            ),
            {
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": title["id"]},
                    "right": {"type": "text", "value": "Paper"},
                },
            },
            format="json",
        )
        self.assertEqual(queried.status_code, 200, queried.content)
        self.assertEqual(queried.json()["items"][0]["id"], record_id)

        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertEqual(stored.data[title["id"]], "Paper")
        self.assertEqual(
            set(stored.data) & {title["id"], amount["id"]},
            {title["id"], amount["id"]},
        )
        first_schema.refresh_from_db()
        self.assertEqual(first_schema.checksum, first_checksum)
        self.assertEqual(
            {item["id"]: item["label"] for item in first_schema.schema["fields"]}[title["id"]],
            "Title",
        )
        amount_report = self.builder_client.get(self._fields_url(f"/{amount['id']}/dependencies"))
        self.assertEqual(amount_report.status_code, 200, amount_report.content)
        self.assertEqual(amount_report.json()["rules"][0]["fieldId"], title["id"])

        unpublished = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/unpublish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(unpublished.status_code, 200, unpublished.content)
        republished = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(republished.status_code, 200, republished.content)
        bind_tenant(self.organization)
        entity = Entity.objects.get(pk=self.entity_id)
        second_schema = EntityVersion.objects.get(pk=entity.active_version_id)
        self.assertNotEqual(str(second_schema.id), schema_id)
        self.assertEqual(
            {item["id"]: item["label"] for item in second_schema.schema["fields"]}[title["id"]],
            "Request title",
        )
        first_schema.refresh_from_db()
        self.assertEqual(
            {item["id"]: item["label"] for item in first_schema.schema["fields"]}[title["id"]],
            "Title",
        )
        still_readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(still_readable.status_code, 200, still_readable.content)
        self.assertEqual(still_readable.json()["record"]["data"][title["id"]], "Paper")
