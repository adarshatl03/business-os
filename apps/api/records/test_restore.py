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
from policy.models import FieldPermission, PermissionPolicy, Role
from records.models import EntityRecord, RecordLink, RecordRevision, RecordUniqueValue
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


class EntityRecordRestoreTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("restore-owner@example.com", self.password)
        self.employee = _activate_user("restore-employee@example.com", self.password)
        self.other_employee = _activate_user("restore-other@example.com", self.password)
        self.auditor = _activate_user("restore-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Restore Org",
            slug="restore-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.employee, self.other_employee, self.auditor):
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
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{memberships[self.auditor.email].id}/roles",
            {"roleKey": "auditor"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{memberships[self.auditor.email].id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.vendor_entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Vendor",
            alias="vendor",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )
        self.vendor_name = EntityField.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            alias="name",
            label="Name",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.code = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="code",
            label="Code",
            field_type=EntityField.FieldType.TEXT,
            unique=True,
        )
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
        )
        self.vendor_lookup = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="vendor",
            label="Vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.vendor_entity.id)},
        )
        self.record_id_field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="record-id",
            label="Record ID",
            field_type=EntityField.FieldType.RECORD_ID,
            read_only=True,
            unique=True,
        )
        for field in (
            self.vendor_name,
            self.title,
            self.code,
            self.salary,
            self.vendor_lookup,
            self.record_id_field,
        ):
            seed_default_field_permissions(organization=self.organization, field=field)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.salary.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        self.vendor_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:restore-vendor-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:restore-request-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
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
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_client = _csrf_client()
        _login(self.other_client, self.other_employee.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)
        self.other_owner = _activate_user("restore-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Restore Other",
            slug="restore-other",
        )
        bind_tenant(self.organization)

    def _collection_url(self, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records"
        )

    def _deleted_url(self, entity_id=None, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records/deleted"
        )

    def _detail_url(self, record_id, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/records/{record_id}"
        )

    def _restore_url(self, record_id, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        return f"{self._detail_url(record_id, organization_id)}/restore"

    def _create_vendor(self, name: str = "Acme"):
        return self.employee_client.post(
            self._collection_url(self.vendor_entity.id),
            {
                "schemaVersionId": str(self.vendor_schema.id),
                "data": {str(self.vendor_name.id): name},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def _create_request(self, *, title: str, code: str, vendor_id: str | None = None):
        payload = {str(self.title.id): title, str(self.code.id): code}
        if vendor_id is not None:
            payload[str(self.vendor_lookup.id)] = vendor_id
        return self.employee_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": payload},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def test_recycle_bin_restore_revalidates_uniqueness_and_keeps_deleted_rows(self) -> None:
        created = self._create_request(title="Paper", code="Alpha")
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        stored.data = {**stored.data, str(self.salary.id): "secret"}
        stored.save()
        deleted = self.employee_client.delete(
            self._detail_url(record_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        live = self.employee_client.get(self._collection_url())
        self.assertEqual(live.status_code, 200, live.content)
        self.assertEqual(live.json()["items"], [])
        recycle = self.employee_client.get(self._deleted_url())
        self.assertEqual(recycle.status_code, 200, recycle.content)
        self.assertEqual([item["id"] for item in recycle.json()["items"]], [record_id])
        self.assertIsNotNone(recycle.json()["items"][0]["deletedAt"])
        self.assertNotIn(str(self.salary.id), recycle.json()["items"][0]["data"])
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertIsNotNone(stored.deleted_at)
        self.assertFalse(RecordUniqueValue.objects.filter(record_id=record_id).exists())
        occupied = self._create_request(title="Ink", code="Alpha")
        self.assertEqual(occupied.status_code, 201, occupied.content)
        conflict = self.employee_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(conflict.status_code, 409, conflict.content)
        self.assertEqual(conflict.json()["error"]["code"], "UNIQUE_CONFLICT")
        self.assertNotIn("Alpha", conflict.content.decode())
        bind_tenant(self.organization)
        stored.refresh_from_db()
        self.assertIsNotNone(stored.deleted_at)
        self.assertEqual(stored.record_version, 2)
        reused = self.employee_client.delete(
            self._detail_url(occupied.json()["record"]["id"]),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(reused.status_code, 200, reused.content)
        restored = self.employee_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(restored.status_code, 200, restored.content)
        self.assertEqual(restored.json()["record"]["recordVersion"], 3)
        self.assertEqual(restored.json()["record"]["data"][str(self.code.id)], "Alpha")
        self.assertEqual(restored["ETag"], '"record-3"')
        detail = self.employee_client.get(self._detail_url(record_id))
        self.assertEqual(detail.status_code, 200, detail.content)
        recycle_after = self.employee_client.get(self._deleted_url())
        self.assertEqual(recycle_after.status_code, 200, recycle_after.content)
        self.assertEqual(
            [item["id"] for item in recycle_after.json()["items"]],
            [occupied.json()["record"]["id"]],
        )
        bind_tenant(self.organization)
        stored.refresh_from_db()
        self.assertIsNone(stored.deleted_at)
        self.assertTrue(
            RecordUniqueValue.objects.filter(
                record_id=record_id,
                field=self.code,
                canonical_value="Alpha",
            ).exists()
        )
        revision = RecordRevision.objects.get(record_id=record_id, record_version=3)
        self.assertEqual(revision.event, RecordRevision.Event.RESTORE)
        self.assertEqual(revision.diff["deleted"]["before"], True)
        self.assertEqual(revision.diff["deleted"]["after"], False)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                target_id=record_id,
                event="record.restore",
            ).exists()
        )
        purge = self.employee_client.delete(
            f"{self._detail_url(occupied.json()['record']['id'])}/purge",
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(purge.status_code, 404)
        bind_tenant(self.organization)
        self.assertTrue(
            EntityRecord.objects.filter(
                pk=occupied.json()["record"]["id"],
                deleted_at__isnull=False,
            ).exists()
        )

    def test_restore_rejects_missing_lookup_targets_until_they_are_restored(self) -> None:
        vendor = self._create_vendor()
        self.assertEqual(vendor.status_code, 201, vendor.content)
        vendor_id = vendor.json()["record"]["id"]
        created = self._create_request(title="Paper", code="Beta", vendor_id=vendor_id)
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        blocked = self.employee_client.delete(
            self._detail_url(vendor_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(blocked.status_code, 409, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "DEPENDENCY_EXISTS")
        deleted_request = self.employee_client.delete(
            self._detail_url(record_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted_request.status_code, 200, deleted_request.content)
        deleted_vendor = self.employee_client.delete(
            self._detail_url(vendor_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted_vendor.status_code, 200, deleted_vendor.content)
        missing_target = self.employee_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(missing_target.status_code, 400, missing_target.content)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertIsNotNone(stored.deleted_at)
        self.assertFalse(RecordLink.objects.filter(source_record_id=record_id).exists())
        restored_vendor = self.employee_client.post(
            self._restore_url(vendor_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(restored_vendor.status_code, 200, restored_vendor.content)
        restored_request = self.employee_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(restored_request.status_code, 200, restored_request.content)
        bind_tenant(self.organization)
        self.assertTrue(
            RecordLink.objects.filter(
                source_record_id=record_id,
                target_record_id=vendor_id,
            ).exists()
        )

    def test_restore_hides_foreign_scope_and_rejects_stale_or_unauthorized_writes(self) -> None:
        created = self._create_request(title="Paper", code="Gamma")
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        deleted = self.employee_client.delete(
            self._detail_url(record_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        hidden = self.other_client.get(self._deleted_url())
        self.assertEqual(hidden.status_code, 200, hidden.content)
        self.assertEqual(hidden.json()["items"], [])
        hidden_restore = self.other_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(hidden_restore.status_code, 404)
        owner_list = self.owner_client.get(self._deleted_url())
        self.assertEqual(owner_list.status_code, 403)
        owner_restore = self.owner_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(owner_restore.status_code, 403)
        auditor_list = self.auditor_client.get(self._deleted_url())
        self.assertEqual(auditor_list.status_code, 200, auditor_list.content)
        self.assertEqual([item["id"] for item in auditor_list.json()["items"]], [record_id])
        auditor_restore = self.auditor_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(auditor_restore.status_code, 403)
        foreign = self.employee_client.post(
            self._restore_url(record_id, self.other_org.id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404)
        stale = self.employee_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "RECORD_VERSION_CONFLICT")
        missing_version = self.employee_client.post(
            self._restore_url(record_id),
            {},
            format="json",
        )
        self.assertEqual(missing_version.status_code, 400, missing_version.content)
        csrf_headers = dict(self.employee_client._credentials)
        self.employee_client.credentials()
        no_csrf = self.employee_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.employee_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403)
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200, closed.content)
        readable = self.employee_client.get(self._deleted_url())
        self.assertEqual(readable.status_code, 200, readable.content)
        denied = self.employee_client.post(
            self._restore_url(record_id),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(denied.status_code, 403, denied.content)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertIsNotNone(stored.deleted_at)
        self.assertEqual(stored.record_version, 2)
