from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.db import connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.migration_execute import execute_schema_migration
from applications.models import Application, ApplicationVersion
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


class SchemaEvolutionSetupMixin:
    password = "synthetic-pass-1"

    def _bootstrap(self, slug: str) -> None:
        cache.clear()
        self.owner = _activate_user(f"{slug}-owner@example.com", self.password)
        self.builder = _activate_user(f"{slug}-builder@example.com", self.password)
        self.employee = _activate_user(f"{slug}-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name=f"{slug} Org",
            slug=slug,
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

    def _url(self, suffix: str) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}{suffix}"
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

    def _publish(self) -> tuple[str, str]:
        published = self.builder_client.post(
            self._url("/publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        with transaction.atomic():
            bind_tenant(self.organization)
            schema_id = str(Entity.objects.get(pk=self.entity_id).active_version_id)
        return schema_id, published.json()["version"]["id"]

    def _create_record(self, schema_id: str, data: dict) -> dict:
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {"schemaVersionId": schema_id, "data": data},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        return created.json()["record"]

    def _preview_and_approve(self) -> str:
        preview = self.builder_client.post(
            self._url("/migrations/preview"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_id = preview.json()["previewId"]
        approved = self.builder_client.post(
            self._url(f"/migrations/{preview_id}/approve"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        return preview_id


class SchemaEvolutionApiTests(SchemaEvolutionSetupMixin, TestCase):
    def setUp(self) -> None:
        self._bootstrap("schema-evolution")

    def test_rename_preserves_stored_values_and_field_id_queries(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id, _version_id = self._publish()
        record = self._create_record(schema_id, {title["id"]: "Paper"})
        renamed = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Request title"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.draft_revision = renamed.json()["draftRevision"]
        self._publish()
        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["data"][title["id"]], "Paper")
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
                }
            },
            format="json",
        )
        self.assertEqual(queried.status_code, 200, queried.content)
        self.assertEqual(queried.json()["items"][0]["id"], record["id"])

    def test_archive_keeps_historical_values_on_later_writes(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        notes = self._add_field({"label": "Notes", "fieldType": "text"})
        schema_id, _version_id = self._publish()
        record = self._create_record(
            schema_id,
            {title["id"]: "Paper", notes["id"]: "Keep"},
        )
        archived = self.builder_client.delete(
            self._fields_url(f"/{notes['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.draft_revision = archived.json()["draftRevision"]
        second_schema, _published = self._publish()
        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["data"][notes["id"]], "Keep")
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
        with transaction.atomic():
            bind_tenant(self.organization)
            stored = EntityRecord.objects.get(pk=record["id"])
            self.assertEqual(stored.data[notes["id"]], "Keep")

    def test_failed_conversion_blocks_publish_and_execute(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        amount = self._add_field({"label": "Amount", "fieldType": "currency"})
        schema_id, version_id = self._publish()
        self._create_record(schema_id, {title["id"]: "Paper", amount["id"]: "12.50"})
        type_change = self.builder_client.patch(
            self._fields_url(f"/{amount['id']}"),
            {"expectedDraftRevision": self.draft_revision, "fieldType": "text"},
            format="json",
        )
        self.assertEqual(type_change.status_code, 400, type_change.content)
        tightened = self.builder_client.patch(
            self._fields_url(f"/{amount['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "configuration": {"precision": 18, "scale": 1, "currency": "INR"},
            },
            format="json",
        )
        self.assertEqual(tightened.status_code, 200, tightened.content)
        self.draft_revision = tightened.json()["draftRevision"]
        classified = self.builder_client.get(self._url("/schema-changes"))
        self.assertEqual(classified.status_code, 200, classified.content)
        self.assertEqual(classified.json()["classification"], "migration_required")
        preview = self.builder_client.post(
            self._url("/migrations/preview"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        self.assertGreaterEqual(preview.json()["invalidRowCount"], 1)
        self.assertIn("INVALID", [item["code"] for item in preview.json()["issues"]])
        self.assertIn("rewrite", [item["action"] for item in preview.json()["suggestedBackfill"]])
        blocked = self.builder_client.post(
            self._url("/publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(blocked.status_code, 409, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "MIGRATION_REQUIRED")
        preview_id = preview.json()["previewId"]
        approved = self.builder_client.post(
            self._url(f"/migrations/{preview_id}/approve"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        refused = self.builder_client.post(
            self._url(f"/migrations/{preview_id}/execute"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(refused.status_code, 400, refused.content)
        with transaction.atomic():
            bind_tenant(self.organization)
            application = Application.objects.get(pk=self.application_id)
            self.assertEqual(str(application.active_version_id), version_id)
            self.assertEqual(ApplicationVersion.objects.filter(application=application).count(), 1)

    def test_new_required_field_needs_backfill_before_migration(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id, version_id = self._publish()
        record = self._create_record(schema_id, {title["id"]: "Paper"})
        notes = self._add_field({"label": "Notes", "fieldType": "text", "required": True})
        preview_id = self._preview_and_approve()
        refused = self.builder_client.post(
            self._url(f"/migrations/{preview_id}/execute"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(refused.status_code, 400, refused.content)
        with transaction.atomic():
            bind_tenant(self.organization)
            application = Application.objects.get(pk=self.application_id)
            self.assertEqual(str(application.active_version_id), version_id)
            stored = EntityRecord.objects.get(pk=record["id"])
            stored.data = {**stored.data, notes["id"]: "Filled"}
            stored.save(update_fields=["data", "updated_at"])
        retry_preview = self._preview_and_approve()
        executed = self.builder_client.post(
            self._url(f"/migrations/{retry_preview}/execute"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(executed.status_code, 200, executed.content)
        with transaction.atomic():
            bind_tenant(self.organization)
            application = Application.objects.get(pk=self.application_id)
            self.assertEqual(str(application.active_version_id), executed.json()["version"]["id"])
            pinned = EntityRecord.objects.get(pk=record["id"])
            self.assertEqual(
                str(pinned.schema_version_id),
                str(Entity.objects.get(pk=self.entity_id).active_version_id),
            )

    def test_failed_publication_leaves_the_live_version_unchanged(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        _schema_id, version_id = self._publish()
        choice = self._add_field({"label": "Priority", "fieldType": "dropdown"})
        blocked = self.builder_client.post(
            self._url("/publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "DRAFT_INVALID")
        with transaction.atomic():
            bind_tenant(self.organization)
            application = Application.objects.get(pk=self.application_id)
            self.assertEqual(str(application.active_version_id), version_id)
            self.assertEqual(ApplicationVersion.objects.filter(application=application).count(), 1)
        self.assertTrue(choice["id"])
        self.assertTrue(title["id"])


class SchemaEvolutionConcurrencyTests(SchemaEvolutionSetupMixin, TransactionTestCase):
    def setUp(self) -> None:
        with transaction.atomic():
            self._bootstrap("schema-evolution-race")

    def test_concurrent_execute_and_record_update_keep_a_consistent_pointer(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id, first_version_id = self._publish()
        record = self._create_record(schema_id, {title["id"]: "Paper"})
        unique = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "unique": True},
            format="json",
        )
        self.assertEqual(unique.status_code, 200, unique.content)
        self.draft_revision = unique.json()["draftRevision"]
        preview_id = self._preview_and_approve()

        def _execute() -> int:
            try:
                client = _csrf_client()
                _login(client, self.builder.email, self.password)
                response = client.post(
                    self._url(f"/migrations/{preview_id}/execute"),
                    {"expectedDraftRevision": self.draft_revision},
                    format="json",
                )
                return response.status_code
            finally:
                connections.close_all()

        def _update() -> int:
            try:
                client = _csrf_client()
                _login(client, self.employee.email, self.password)
                response = client.patch(
                    f"/api/v1/organizations/{self.organization.id}/records/{record['id']}",
                    {
                        "schemaVersionId": schema_id,
                        "expectedRecordVersion": record["recordVersion"],
                        "changes": {title["id"]: "Ink"},
                    },
                    format="json",
                )
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            execute_future = pool.submit(_execute)
            update_future = pool.submit(_update)
            execute_status = execute_future.result()
            update_status = update_future.result()

        self.assertEqual(execute_status, 200)
        self.assertIn(update_status, {200, 409})
        with transaction.atomic():
            bind_tenant(self.organization)
            application = Application.objects.get(pk=self.application_id)
            self.assertNotEqual(str(application.active_version_id), first_version_id)
            self.assertEqual(
                ApplicationVersion.objects.filter(application=application).count(),
                2,
            )
            stored = EntityRecord.objects.get(pk=record["id"])
            self.assertEqual(
                str(stored.schema_version_id),
                str(Entity.objects.get(pk=self.entity_id).active_version_id),
            )
            recovery = self.builder_client.get(self._url("/migrations/recovery"))
            self.assertEqual(recovery.status_code, 200, recovery.content)
            self.assertTrue(recovery.json()["recoverable"])
            self.assertEqual(recovery.json()["schemaPinMismatchCount"], 0)

    def test_interrupted_migration_rolls_back_to_the_previous_published_schema(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id, version_id = self._publish()
        self._create_record(schema_id, {title["id"]: "Paper"})
        unique = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "unique": True},
            format="json",
        )
        self.assertEqual(unique.status_code, 200, unique.content)
        self.draft_revision = unique.json()["draftRevision"]
        preview_id = self._preview_and_approve()
        with (
            patch(
                "applications.migration_execute._pin_live_records_to_published_schema",
                side_effect=RuntimeError("interrupted"),
            ),
            self.assertRaises(RuntimeError),
            transaction.atomic(),
        ):
            bind_tenant(self.organization)
            execute_schema_migration(
                actor=self.builder,
                organization=self.organization,
                application_id=self.application_id,
                preview_id=preview_id,
                expected_draft_revision=self.draft_revision,
            )
        with transaction.atomic():
            bind_tenant(self.organization)
            application = Application.objects.get(pk=self.application_id)
            self.assertEqual(str(application.active_version_id), version_id)
            self.assertEqual(ApplicationVersion.objects.filter(application=application).count(), 1)
            stored = EntityRecord.objects.filter(
                organization=self.organization,
                entity_id=self.entity_id,
                deleted_at__isnull=True,
            ).get()
            self.assertEqual(str(stored.schema_version_id), schema_id)
        recovery = self.builder_client.get(self._url("/migrations/recovery"))
        self.assertEqual(recovery.status_code, 200, recovery.content)
        self.assertEqual(recovery.json()["activeVersionId"], version_id)
        self.assertTrue(recovery.json()["recoverable"])
        self.assertEqual(recovery.json()["schemaPinMismatchCount"], 0)
