from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from audit.models import AuditEvent
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import PermissionPolicy, Role
from records.models import EntityRecord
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


class EntityRecordApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("record-api-owner@example.com", self.password)
        self.builder = _activate_user("record-api-builder@example.com", self.password)
        self.employee = _activate_user("record-api-employee@example.com", self.password)
        self.other_employee = _activate_user("record-api-other-emp@example.com", self.password)
        self.auditor = _activate_user("record-api-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Record API Org",
            slug="record-api-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.builder, self.employee, self.other_employee, self.auditor):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            memberships[user.email] = accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        for user, role_key in (
            (self.builder, "builder"),
            (self.auditor, "auditor"),
        ):
            assigned = self.owner_client.post(
                f"/api/v1/organizations/{self.organization.id}/members/"
                f"{memberships[user.email].id}/roles",
                {"roleKey": role_key},
                format="json",
            )
            self.assertEqual(assigned.status_code, 200, assigned.content)
            revoked = self.owner_client.delete(
                f"/api/v1/organizations/{self.organization.id}/members/"
                f"{memberships[user.email].id}/roles/employee",
                format="json",
            )
            self.assertEqual(revoked.status_code, 200, revoked.content)
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        self.application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=self.application,
            name="Request",
            alias="request",
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            required=True,
            configuration={"maxValue": "100000.00"},
        )
        self.notes = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            label="Notes",
            field_type=EntityField.FieldType.TEXT,
            default_value="n/a",
        )
        self.record_id = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="record-id",
            label="Record ID",
            field_type=EntityField.FieldType.RECORD_ID,
            read_only=True,
            unique=True,
        )
        for field in (self.title, self.amount, self.notes, self.record_id):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:record-api-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee_role,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.delete",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": "own"},
        )
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_employee_client = _csrf_client()
        _login(self.other_employee_client, self.other_employee.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)
        self.other_owner = _activate_user("record-api-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Record API Other",
            slug="record-api-other",
        )
        bind_tenant(self.organization)

    def _collection_url(self, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records"
        )

    def _detail_url(self, record_id, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/records/{record_id}"
        )

    def _valid_data(self, title: str = "Paper") -> dict:
        return {str(self.title.id): title, str(self.amount.id): "60000.00"}

    def test_employee_can_create_read_update_and_delete_own_records(self) -> None:
        created = self.employee_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": self._valid_data("  Paper  ")},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record = created.json()["record"]
        self.assertEqual(record["data"][str(self.title.id)], "Paper")
        self.assertEqual(record["data"][str(self.amount.id)], "60000.00")
        self.assertEqual(record["data"][str(self.notes.id)], "n/a")
        self.assertEqual(record["data"][str(self.record_id.id)], record["id"])
        self.assertEqual(record["recordVersion"], 1)
        listed = self.employee_client.get(self._collection_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual([item["id"] for item in listed.json()["items"]], [record["id"]])
        detail = self.employee_client.get(self._detail_url(record["id"]))
        self.assertEqual(detail.status_code, 200, detail.content)
        updated = self.employee_client.patch(
            self._detail_url(record["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Ink"},
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["record"]["data"][str(self.title.id)], "Ink")
        self.assertEqual(updated.json()["record"]["data"][str(self.amount.id)], "60000.00")
        self.assertEqual(updated.json()["record"]["recordVersion"], 2)
        unset = self.employee_client.patch(
            self._detail_url(record["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 2,
                "changes": {},
                "unsetFieldIds": [str(self.notes.id)],
            },
            format="json",
        )
        self.assertEqual(unset.status_code, 200, unset.content)
        self.assertNotIn(str(self.notes.id), unset.json()["record"]["data"])
        stale = self.employee_client.patch(
            self._detail_url(record["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Stale"},
            },
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "RECORD_VERSION_CONFLICT")
        deleted = self.employee_client.delete(
            self._detail_url(record["id"]),
            {"expectedRecordVersion": 3},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        missing = self.employee_client.get(self._detail_url(record["id"]))
        self.assertEqual(missing.status_code, 404)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record["id"])
        self.assertIsNotNone(stored.deleted_at)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                target_id=record["id"],
                event="record.create",
            ).exists()
        )

    def test_invalid_unknown_and_unauthorized_writes_are_rejected(self) -> None:
        invalid = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper", str(self.amount.id): 60000},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(invalid.status_code, 400, invalid.content)
        unknown = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {"title": "Paper", str(self.amount.id): "60000.00"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(unknown.status_code, 400, unknown.content)
        system_write = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {**self._valid_data(), str(self.record_id.id): str(uuid4())},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(system_write.status_code, 400, system_write.content)
        extra = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": self._valid_data(),
                "sql": "select 1",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(extra.status_code, 400, extra.content)
        owner_denied = self.owner_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": self._valid_data()},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(owner_denied.status_code, 403)
        builder_denied = self.builder_client.get(self._collection_url())
        self.assertEqual(builder_denied.status_code, 403)
        csrf_headers = dict(self.employee_client._credentials)
        self.employee_client.credentials()
        no_csrf = self.employee_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": self._valid_data()},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.employee_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403)
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)

    def test_currency_values_persist_as_canonical_strings(self) -> None:
        created = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper", str(self.amount.id): "60000.0"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        self.assertEqual(created.json()["record"]["data"][str(self.amount.id)], "60000.00")
        self.assertIsInstance(created.json()["record"]["data"][str(self.amount.id)], str)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertEqual(stored.data[str(self.amount.id)], "60000.00")
        self.assertIsInstance(stored.data[str(self.amount.id)], str)
        over_range = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper", str(self.amount.id): "100000.01"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(over_range.status_code, 400, over_range.content)
        json_number = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper", str(self.amount.id): 60000},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(json_number.status_code, 400, json_number.content)

    def test_patch_merge_rejects_conflicts_and_required_unsets(self) -> None:
        created = self.employee_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": self._valid_data()},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        conflict = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.notes.id): "Keep"},
                "unsetFieldIds": [str(self.notes.id)],
            },
            format="json",
        )
        self.assertEqual(conflict.status_code, 400, conflict.content)
        required_unset = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {},
                "unsetFieldIds": [str(self.title.id)],
            },
            format="json",
        )
        self.assertEqual(required_unset.status_code, 400, required_unset.content)
        system_change = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.record_id.id): str(uuid4())},
            },
            format="json",
        )
        self.assertEqual(system_change.status_code, 400, system_change.content)
        replacement = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "data": self._valid_data("Nope"),
            },
            format="json",
        )
        self.assertEqual(replacement.status_code, 400, replacement.content)

    def test_own_scope_foreign_tenant_and_auditor_reads(self) -> None:
        created = self.employee_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": self._valid_data()},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        hidden = self.other_employee_client.get(self._detail_url(record_id))
        self.assertEqual(hidden.status_code, 404)
        hidden_list = self.other_employee_client.get(self._collection_url())
        self.assertEqual(hidden_list.status_code, 200, hidden_list.content)
        self.assertEqual(hidden_list.json()["items"], [])
        hidden_update = self.other_employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Stolen"},
            },
            format="json",
        )
        self.assertEqual(hidden_update.status_code, 404)
        auditor_list = self.auditor_client.get(self._collection_url())
        self.assertEqual(auditor_list.status_code, 200, auditor_list.content)
        self.assertEqual([item["id"] for item in auditor_list.json()["items"]], [record_id])
        auditor_write = self.auditor_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Audit"},
            },
            format="json",
        )
        self.assertEqual(auditor_write.status_code, 403)
        foreign = self.employee_client.get(
            self._detail_url(record_id, organization_id=self.other_org.id)
        )
        self.assertEqual(foreign.status_code, 404)
        missing_entity = self.employee_client.get(self._collection_url(uuid4()))
        self.assertEqual(missing_entity.status_code, 404)
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200, closed.content)
        readable = self.employee_client.get(self._detail_url(record_id))
        self.assertEqual(readable.status_code, 200, readable.content)
        denied = self.employee_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": self._valid_data("Closed")},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(denied.status_code, 403, denied.content)
