import json
from copy import deepcopy
from pathlib import Path

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.publish import _entity_schema
from applications.schema_compat import classify_entity_schema_changes
from entities.models import Entity
from identity.models import User
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "schema-changes.v1.json"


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


class SchemaChangeFixtureTests(SimpleTestCase):
    def test_shared_fixture_lists_compatibility_classes(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertEqual(fixture["classes"], ["compatible", "migration_required", "blocked"])
        self.assertIn("typeChange", fixture["migrationRequiredKinds"])
        self.assertEqual(fixture["blockedKinds"], ["archiveReferencedField"])


class SchemaChangeApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("schema-owner@example.com", self.password)
        self.builder = _activate_user("schema-builder@example.com", self.password)
        self.employee = _activate_user("schema-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Schema Org",
            slug="schema-org",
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
        self.other_owner = _activate_user("schema-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Schema Other",
            slug="schema-other",
        )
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

    def _url(self) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/schema-changes"
        )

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

    def _publish(self) -> None:
        published = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)

    def test_classifies_compatible_and_migration_required_draft_changes(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text"})
        amount = self._add_field({"label": "Amount", "fieldType": "currency"})
        self._publish()
        renamed = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Request title"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.draft_revision = renamed.json()["draftRevision"]
        compatible = self.builder_client.get(self._url())
        self.assertEqual(compatible.status_code, 200, compatible.content)
        self.assertEqual(compatible.json()["classification"], "compatible")
        self.assertTrue(compatible.json()["compatible"])
        self.assertIn("display", [item["kind"] for item in compatible.json()["changes"]])

        required = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "required": True},
            format="json",
        )
        self.assertEqual(required.status_code, 200, required.content)
        self.draft_revision = required.json()["draftRevision"]
        unique = self.builder_client.patch(
            self._fields_url(f"/{amount['id']}"),
            {"expectedDraftRevision": self.draft_revision, "unique": True},
            format="json",
        )
        self.assertEqual(unique.status_code, 200, unique.content)
        self.draft_revision = unique.json()["draftRevision"]
        tighter = self.builder_client.patch(
            self._fields_url(f"/{amount['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "configuration": {"currency": "INR", "precision": 18, "scale": 1},
            },
            format="json",
        )
        self.assertEqual(tighter.status_code, 200, tighter.content)
        self.draft_revision = tighter.json()["draftRevision"]
        notes = self._add_field({"label": "Notes", "fieldType": "text", "required": True})
        report = self.builder_client.get(self._url())
        self.assertEqual(report.status_code, 200, report.content)
        payload = report.json()
        self.assertEqual(payload["classification"], "migration_required")
        self.assertFalse(payload["compatible"])
        kinds = {item["kind"] for item in payload["changes"]}
        self.assertTrue(
            {"required", "unique", "precisionOrConfiguration", "addRequiredField"} <= kinds
        )
        self.assertTrue(notes["required"])

    def test_unpublished_draft_reports_no_published_diff(self) -> None:
        self._add_field({"label": "Title", "fieldType": "text"})
        report = self.builder_client.get(self._url())
        self.assertEqual(report.status_code, 200, report.content)
        self.assertEqual(report.json()["classification"], "compatible")
        self.assertEqual(report.json()["changes"], [])

    def test_classifies_relationship_validation_and_type_changes(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text"})
        amount = self._add_field({"label": "Amount", "fieldType": "currency"})
        vendor = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Vendor"},
            format="json",
        )
        self.assertEqual(vendor.status_code, 201, vendor.content)
        vendor_id = vendor.json()["entity"]["id"]
        self.draft_revision = vendor.json()["draftRevision"]
        lookup = self._add_field(
            {
                "label": "Related request",
                "fieldType": "lookup",
                "configuration": {"targetEntityId": self.entity_id},
            }
        )
        self._publish()
        retargeted = self.builder_client.patch(
            self._fields_url(f"/{lookup['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "configuration": {"targetEntityId": vendor_id},
            },
            format="json",
        )
        self.assertEqual(retargeted.status_code, 200, retargeted.content)
        self.draft_revision = retargeted.json()["draftRevision"]
        validated = self.builder_client.patch(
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
                                "right": {"type": "currency", "value": "50000.00"},
                            },
                        },
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(validated.status_code, 200, validated.content)
        report = self.builder_client.get(self._url())
        self.assertEqual(report.status_code, 200, report.content)
        kinds = {item["kind"] for item in report.json()["changes"]}
        self.assertEqual(report.json()["classification"], "migration_required")
        self.assertIn("relationshipTarget", kinds)
        self.assertIn("validation", kinds)
        bind_tenant(self.organization)
        entity = Entity.objects.get(pk=self.entity_id)
        published = entity.active_version.schema
        draft = deepcopy(_entity_schema(organization=self.organization, entity=entity))
        for field in draft["fields"]:
            if field["id"] == title["id"]:
                field["fieldType"] = "multiline"
        type_changes = classify_entity_schema_changes(
            organization=self.organization,
            entity=entity,
            published=published,
            draft=draft,
        )
        self.assertIn("typeChange", [item["kind"] for item in type_changes])
        self.assertEqual(
            next(item for item in type_changes if item["kind"] == "typeChange")["classification"],
            "migration_required",
        )

    def test_classifies_unused_and_referenced_field_archives(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text"})
        amount = self._add_field({"label": "Amount", "fieldType": "currency"})
        unused = self._add_field({"label": "Temp note", "fieldType": "text"})
        ruled = self.builder_client.patch(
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
                                "right": {"type": "currency", "value": "50000.00"},
                            },
                        },
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(ruled.status_code, 200, ruled.content)
        self.draft_revision = ruled.json()["draftRevision"]
        self._publish()
        archived = self.builder_client.delete(
            self._fields_url(f"/{unused['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.draft_revision = archived.json()["draftRevision"]
        compatible = self.builder_client.get(self._url())
        self.assertEqual(compatible.status_code, 200, compatible.content)
        self.assertEqual(compatible.json()["classification"], "compatible")
        self.assertIn(
            "archiveUnusedField",
            [item["kind"] for item in compatible.json()["changes"]],
        )
        bind_tenant(self.organization)
        entity = Entity.objects.get(pk=self.entity_id)
        published = entity.active_version.schema
        draft = deepcopy(_entity_schema(organization=self.organization, entity=entity))
        draft["fields"] = [field for field in draft["fields"] if field["id"] != amount["id"]]
        blocked = classify_entity_schema_changes(
            organization=self.organization,
            entity=entity,
            published=published,
            draft=draft,
        )
        referenced = next(item for item in blocked if item["fieldId"] == amount["id"])
        self.assertEqual(referenced["kind"], "archiveReferencedField")
        self.assertEqual(referenced["classification"], "blocked")

    def test_schema_change_report_requires_configure_and_hides_foreign_apps(self) -> None:
        self._add_field({"label": "Title", "fieldType": "text"})
        employee = self.employee_client.get(self._url())
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.get(self._url())
        self.assertEqual(owner.status_code, 403, owner.content)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/schema-changes"
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().get(self._url())
        self.assertEqual(anonymous.status_code, 401, anonymous.content)
