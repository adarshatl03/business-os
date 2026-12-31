import json
from pathlib import Path
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from entities.models import Entity
from forms.services import create_form
from identity.models import User
from records.models import RecordLink, SavedFilter
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "field-dependencies.v1.json"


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


class FieldDependencyFixtureTests(SimpleTestCase):
    def test_shared_fixture_lists_scanned_surfaces(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertEqual(
            fixture["scans"],
            [
                "rules",
                "forms",
                "views",
                "lookupLinks",
                "workflows",
                "permissions",
                "templates",
                "savedFilters",
            ],
        )


class FieldDependencyApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("field-dep-owner@example.com", self.password)
        self.builder = _activate_user("field-dep-builder@example.com", self.password)
        self.employee = _activate_user("field-dep-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Field Dep Org",
            slug="field-dep-org",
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
        self.other_owner = _activate_user("field-dep-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Field Dep Other",
            slug="field-dep-other",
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

    def _fields_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/fields{suffix}"
        )

    def _add_field(self, label: str, field_type: str = "text") -> dict:
        created = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": label,
                "fieldType": field_type,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["field"]

    def test_scanner_reports_rule_and_permission_references(self) -> None:
        title = self._add_field("Title")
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
                                "right": {"type": "currency", "value": "50000.00"},
                            },
                        },
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        report = self.builder_client.get(self._fields_url(f"/{amount['id']}/dependencies"))
        self.assertEqual(report.status_code, 200, report.content)
        payload = report.json()
        self.assertTrue(payload["referenced"])
        self.assertFalse(payload["canArchive"])
        self.assertEqual(payload["rules"][0]["fieldId"], title["id"])
        self.assertEqual(payload["rules"][0]["alias"], "title")
        self.assertGreaterEqual(len(payload["permissions"]), 1)
        self.assertEqual(payload["forms"], [])
        self.assertEqual(payload["views"], [])
        self.assertEqual(payload["workflows"], [])
        self.assertEqual(payload["templates"], [])
        title_report = self.builder_client.get(self._fields_url(f"/{title['id']}/dependencies"))
        self.assertEqual(title_report.status_code, 200, title_report.content)
        self.assertEqual(title_report.json()["rules"], [])
        self.assertTrue(title_report.json()["canArchive"])

    def test_scanner_reports_lookup_links_and_saved_filters(self) -> None:
        title = self._add_field("Title")
        lookup = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Related request",
                "fieldType": "lookup",
                "configuration": {"targetEntityId": self.entity_id},
            },
            format="json",
        )
        self.assertEqual(lookup.status_code, 201, lookup.content)
        self.draft_revision = lookup.json()["draftRevision"]
        lookup_id = lookup.json()["field"]["id"]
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
        entity = Entity.objects.get(pk=self.entity_id)
        schema_id = str(entity.active_version_id)
        first = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {"schemaVersionId": schema_id, "data": {title["id"]: "Paper"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(first.status_code, 201, first.content)
        second = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": schema_id,
                "data": {title["id"]: "Linked", lookup_id: first.json()["record"]["id"]},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(second.status_code, 201, second.content)
        bind_tenant(self.organization)
        saved_filter = SavedFilter.objects.create(
            organization=self.organization,
            entity=entity,
            owner=self.employee,
            schema_version=entity.active_version,
            name="Open requests",
            query={
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": title["id"]},
                    "right": {"type": "text", "value": "Paper"},
                }
            },
        )
        lookup_report = self.builder_client.get(self._fields_url(f"/{lookup_id}/dependencies"))
        self.assertEqual(lookup_report.status_code, 200, lookup_report.content)
        lookup_payload = lookup_report.json()
        self.assertEqual(len(lookup_payload["lookupLinks"]), 1)
        self.assertEqual(set(lookup_payload["lookupLinks"][0]), {"id"})
        self.assertFalse(lookup_payload["canArchive"])
        self.assertNotIn(first.json()["record"]["id"], lookup_report.content.decode())
        self.assertNotIn(second.json()["record"]["id"], lookup_report.content.decode())
        title_report = self.builder_client.get(self._fields_url(f"/{title['id']}/dependencies"))
        self.assertEqual(title_report.status_code, 200, title_report.content)
        title_payload = title_report.json()
        self.assertEqual(title_payload["savedFilters"], [{"id": str(saved_filter.id)}])
        self.assertFalse(title_payload["canArchive"])
        self.assertNotIn("Open requests", title_report.content.decode())
        bind_tenant(self.organization)
        self.assertTrue(
            RecordLink.objects.filter(
                organization=self.organization,
                source_field_id=lookup_id,
            ).exists()
        )

    def test_dependency_scan_requires_configure_and_hides_foreign_fields(self) -> None:
        title = self._add_field("Title")
        url = self._fields_url(f"/{title['id']}/dependencies")
        employee = self.employee_client.get(url)
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.get(url)
        self.assertEqual(owner.status_code, 403, owner.content)
        missing = self.builder_client.get(self._fields_url(f"/{uuid4()}/dependencies"))
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/fields/"
            f"{title['id']}/dependencies"
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().get(url)
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

    def test_scanner_reports_form_layout_references(self) -> None:
        title = self._add_field("Title")
        notes = self._add_field("Notes")
        bind_tenant(self.organization)
        entity = Entity.objects.get(pk=self.entity_id)
        form = create_form(
            organization=self.organization,
            entity=entity,
            name="Purchase request",
            alias="purchase-request",
            definition={
                "formatVersion": 1,
                "name": "Purchase request",
                "modes": ["create"],
                "layout": [
                    {
                        "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3",
                        "kind": "field",
                        "fieldId": title["id"],
                        "span": 12,
                    }
                ],
            },
        )
        report = self.builder_client.get(self._fields_url(f"/{title['id']}/dependencies"))
        self.assertEqual(report.status_code, 200, report.content)
        payload = report.json()
        self.assertEqual(payload["forms"], [{"id": str(form.id), "alias": form.alias}])
        self.assertFalse(payload["canArchive"])
        notes_report = self.builder_client.get(self._fields_url(f"/{notes['id']}/dependencies"))
        self.assertEqual(notes_report.status_code, 200, notes_report.content)
        self.assertEqual(notes_report.json()["forms"], [])
        self.assertTrue(notes_report.json()["canArchive"])
        blocked = self.builder_client.delete(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(blocked.status_code, 409, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "DEPENDENCY_EXISTS")

    def test_archive_blocks_referenced_fields_and_allows_unreferenced_archive(self) -> None:
        title = self._add_field("Title")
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
                                "right": {"type": "currency", "value": "50000.00"},
                            },
                        },
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.draft_revision = patched.json()["draftRevision"]
        blocked = self.builder_client.delete(
            self._fields_url(f"/{amount['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(blocked.status_code, 409, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "DEPENDENCY_EXISTS")
        listed = self.builder_client.get(self._fields_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertIn(amount["id"], [item["id"] for item in listed.json()["fields"]])
        cleared = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "validation": []},
            format="json",
        )
        self.assertEqual(cleared.status_code, 200, cleared.content)
        self.draft_revision = cleared.json()["draftRevision"]
        archived = self.builder_client.delete(
            self._fields_url(f"/{amount['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.assertEqual(archived.json()["field"]["status"], "archived")
