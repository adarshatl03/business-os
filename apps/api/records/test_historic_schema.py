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
from records.historic import READS_DURING_MIGRATION
from records.models import EntityRecord
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "historic-schema-read.v1.json"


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


class HistoricSchemaFixtureTests(SimpleTestCase):
    def test_shared_fixture_defines_historic_reads(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertEqual(fixture["recordSchemaVersion"], "pinned")
        self.assertEqual(fixture["readInterpretation"], "stored schemaVersionId")
        self.assertTrue(fixture["currentLabelsWhereIdsExist"])
        self.assertTrue(fixture["archivedFieldValuesRemainReadable"])
        self.assertEqual(fixture["writeSchemaVersion"], "currentPublished")
        self.assertTrue(fixture["successfulWritePinsCurrentSchema"])
        self.assertTrue(fixture["writesRetainArchivedValues"])
        self.assertEqual(fixture["readsDuringMigration"], "lastCommittedPublishedPointer")
        self.assertTrue(fixture["migrationPinsLiveRecords"])


class HistoricSchemaApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("historic-schema-owner@example.com", self.password)
        self.builder = _activate_user("historic-schema-builder@example.com", self.password)
        self.employee = _activate_user("historic-schema-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Historic Schema Org",
            slug="historic-schema-org",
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

    def _schema_url(self, schema_version_id: str | None = None) -> str:
        url = f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/schema"
        if schema_version_id is None:
            return url
        return f"{url}?schemaVersionId={schema_version_id}"

    def _add_field(self, payload: dict) -> dict:
        created = self.builder_client.post(
            self._fields_url(),
            {"expectedDraftRevision": self.draft_revision, **payload},
            format="json",
        )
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

    def _create_record(self, schema_id: str, data: dict) -> dict:
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {"schemaVersionId": schema_id, "data": data},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        return created.json()["record"]

    def test_compatible_publish_keeps_pinned_reads_and_current_labels(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        first_schema = self._publish()
        record = self._create_record(first_schema, {title["id"]: "Paper"})
        renamed = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Request title"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.draft_revision = renamed.json()["draftRevision"]
        second_schema = self._publish()
        self.assertNotEqual(first_schema, second_schema)

        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["schemaVersionId"], first_schema)
        self.assertEqual(readable.json()["record"]["data"][title["id"]], "Paper")

        queried = self.employee_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/entities/"
                f"{self.entity_id}/records/query"
            ),
            {},
            format="json",
        )
        self.assertEqual(queried.status_code, 200, queried.content)
        self.assertEqual(queried.json()["items"][0]["schemaVersionId"], first_schema)

        current = self.employee_client.get(self._schema_url())
        self.assertEqual(current.status_code, 200, current.content)
        self.assertEqual(current.json()["schemaVersionId"], second_schema)
        self.assertTrue(current.json()["current"])
        current_labels = {item["id"]: item["label"] for item in current.json()["fields"]}
        self.assertEqual(current_labels[title["id"]], "Request title")
        self.assertEqual(current.json()["readsDuringMigration"], READS_DURING_MIGRATION)

        pinned = self.employee_client.get(self._schema_url(first_schema))
        self.assertEqual(pinned.status_code, 200, pinned.content)
        self.assertEqual(pinned.json()["schemaVersionId"], first_schema)
        self.assertFalse(pinned.json()["current"])
        pinned_labels = {item["id"]: item["label"] for item in pinned.json()["fields"]}
        self.assertEqual(pinned_labels[title["id"]], "Title")

        stale = self.employee_client.patch(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}",
            {
                "schemaVersionId": first_schema,
                "expectedRecordVersion": record["recordVersion"],
                "changes": {title["id"]: "Ink"},
            },
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "SCHEMA_VERSION_CONFLICT")

        patched = self.employee_client.patch(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}",
            {
                "schemaVersionId": second_schema,
                "expectedRecordVersion": record["recordVersion"],
                "changes": {title["id"]: "Ink"},
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.assertEqual(patched.json()["record"]["schemaVersionId"], second_schema)
        self.assertEqual(patched.json()["record"]["data"][title["id"]], "Ink")

        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record["id"])
        self.assertEqual(str(stored.schema_version_id), second_schema)
        first_snapshot = EntityVersion.objects.get(pk=first_schema)
        first_labels = {item["id"]: item["label"] for item in first_snapshot.schema["fields"]}
        self.assertEqual(first_labels[title["id"]], "Title")

    def test_archived_field_values_remain_readable_and_survive_later_writes(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        notes = self._add_field({"label": "Notes", "fieldType": "text"})
        first_schema = self._publish()
        record = self._create_record(
            first_schema,
            {title["id"]: "Paper", notes["id"]: "Keep"},
        )
        archived = self.builder_client.delete(
            self._fields_url(f"/{notes['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.draft_revision = archived.json()["draftRevision"]
        second_schema = self._publish()

        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["data"][notes["id"]], "Keep")
        self.assertEqual(readable.json()["record"]["schemaVersionId"], first_schema)

        current = self.builder_client.get(self._schema_url())
        self.assertEqual(current.status_code, 200, current.content)
        current_ids = {item["id"] for item in current.json()["fields"]}
        self.assertNotIn(notes["id"], current_ids)

        pinned = self.employee_client.get(self._schema_url(first_schema))
        self.assertEqual(pinned.status_code, 200, pinned.content)
        pinned_ids = {item["id"] for item in pinned.json()["fields"]}
        self.assertIn(notes["id"], pinned_ids)

        patched = self.employee_client.patch(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}",
            {
                "schemaVersionId": second_schema,
                "expectedRecordVersion": record["recordVersion"],
                "changes": {title["id"]: "Ink"},
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record["id"])
        self.assertEqual(stored.data[notes["id"]], "Keep")
        self.assertEqual(str(stored.schema_version_id), second_schema)

    def test_failed_migration_keeps_reads_on_the_previous_published_schema(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        first_schema = self._publish()
        record = self._create_record(first_schema, {title["id"]: "Paper"})
        notes = self._add_field({"label": "Notes", "fieldType": "text", "required": True})
        preview = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/preview"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_id = preview.json()["previewId"]
        approved = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/approve"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        refused = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/execute"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(refused.status_code, 400, refused.content)
        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["schemaVersionId"], first_schema)
        self.assertEqual(readable.json()["record"]["data"][title["id"]], "Paper")
        self.assertNotIn(notes["id"], readable.json()["record"]["data"])
        current = self.employee_client.get(self._schema_url())
        self.assertEqual(current.status_code, 200, current.content)
        self.assertEqual(current.json()["schemaVersionId"], first_schema)

    def test_successful_migration_pins_live_records_to_the_new_schema(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        first_schema = self._publish()
        record = self._create_record(first_schema, {title["id"]: "Paper"})
        unique = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "unique": True},
            format="json",
        )
        self.assertEqual(unique.status_code, 200, unique.content)
        self.draft_revision = unique.json()["draftRevision"]
        preview = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/preview"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_id = preview.json()["previewId"]
        approved = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/approve"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        executed = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/execute"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(executed.status_code, 200, executed.content)
        bind_tenant(self.organization)
        second_schema = str(Entity.objects.get(pk=self.entity_id).active_version_id)
        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["schemaVersionId"], second_schema)
        self.assertEqual(readable.json()["record"]["data"][title["id"]], "Paper")
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record["id"])
        self.assertEqual(str(stored.schema_version_id), second_schema)

    def test_schema_reads_require_grants_and_hide_foreign_entities(self) -> None:
        self._add_field({"label": "Title", "fieldType": "text", "required": True})
        self._publish()
        owner = self.owner_client.get(self._schema_url())
        self.assertEqual(owner.status_code, 403, owner.content)
        builder = self.builder_client.get(self._schema_url())
        self.assertEqual(builder.status_code, 200, builder.content)
        anonymous = APIClient()
        anon = anonymous.get(self._schema_url())
        self.assertEqual(anon.status_code, 401, anon.content)
        missing = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{uuid4()}/schema"
        )
        self.assertEqual(missing.status_code, 404, missing.content)
