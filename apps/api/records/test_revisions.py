from uuid import uuid4

import psycopg
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from audit.models import AuditEvent
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, PermissionPolicy, Role
from records.models import EntityRecord, RecordRevision
from tenancy.db_roles import RUNTIME_ROLE, grant_runtime_on_current_database, runtime_connect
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


class EntityRecordRevisionTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("revision-owner@example.com", self.password)
        self.employee = _activate_user("revision-employee@example.com", self.password)
        self.other_employee = _activate_user("revision-other@example.com", self.password)
        self.auditor = _activate_user("revision-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Revision Org",
            slug="revision-org",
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
            required=True,
        )
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
        )
        for field in (self.title, self.salary):
            seed_default_field_permissions(organization=self.organization, field=field)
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
            checksum="sha256:revision-1",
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
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_client = _csrf_client()
        _login(self.other_client, self.other_employee.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)
        self.other_owner = _activate_user("revision-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Revision Other",
            slug="revision-other",
        )
        bind_tenant(self.organization)

    def _collection_url(self) -> str:
        return f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records"

    def _detail_url(self, record_id) -> str:  # type: ignore[no-untyped-def]
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def _history_url(self, record_id, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/records/"
            f"{record_id}/history"
        )

    def _create(self, title: str = "Paper"):  # type: ignore[no-untyped-def]
        created = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): title},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        return created.json()["record"]

    def test_mutations_append_masked_history_and_link_audit_events(self) -> None:
        record = self._create()
        record_id = record["id"]
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        stored.data[str(self.salary.id)] = "90000"
        stored.save(update_fields=["data", "updated_at"])
        updated = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Ink"},
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        history = self.employee_client.get(self._history_url(record_id))
        self.assertEqual(history.status_code, 200, history.content)
        items = history.json()["items"]
        self.assertEqual([item["recordVersion"] for item in items], [2, 1])
        self.assertEqual(items[0]["event"], "update")
        self.assertEqual(items[1]["event"], "create")
        self.assertEqual(items[0]["snapshot"][str(self.title.id)], "Ink")
        self.assertEqual(items[0]["diff"][str(self.title.id)]["after"], "Ink")
        self.assertNotIn(str(self.salary.id), items[0]["snapshot"])
        self.assertNotIn(str(self.salary.id), items[0]["diff"])
        bind_tenant(self.organization)
        revisions = list(
            RecordRevision.objects.filter(record_id=record_id).order_by("record_version")
        )
        self.assertEqual(len(revisions), 2)
        self.assertEqual(revisions[1].snapshot[str(self.salary.id)], "90000")
        audit = AuditEvent.objects.get(pk=revisions[1].audit_event_id)
        self.assertEqual(audit.event, "record.update")
        self.assertEqual(audit.after["revisionId"], str(revisions[1].id))
        auditor = self.auditor_client.get(self._history_url(record_id))
        self.assertEqual(auditor.status_code, 200, auditor.content)
        self.assertEqual(auditor.json()["items"][0]["snapshot"][str(self.salary.id)], "90000")

    def test_history_hides_foreign_scope_and_deleted_records_remain_readable(self) -> None:
        record = self._create()
        record_id = record["id"]
        hidden = self.other_client.get(self._history_url(record_id))
        self.assertEqual(hidden.status_code, 404)
        owner_denied = self.owner_client.get(self._history_url(record_id))
        self.assertEqual(owner_denied.status_code, 403)
        foreign = self.employee_client.get(self._history_url(record_id, self.other_org.id))
        self.assertEqual(foreign.status_code, 404)
        deleted = self.employee_client.delete(
            self._detail_url(record_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        history = self.employee_client.get(self._history_url(record_id))
        self.assertEqual(history.status_code, 200, history.content)
        self.assertEqual(history.json()["items"][0]["event"], "delete")
        self.assertEqual(history.json()["items"][0]["diff"]["deleted"]["after"], True)
        replay = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="revision-replay-1",
        )
        self.assertEqual(replay.status_code, 201, replay.content)
        again = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="revision-replay-1",
        )
        self.assertEqual(again.status_code, 201, again.content)
        bind_tenant(self.organization)
        self.assertEqual(
            RecordRevision.objects.filter(record_id=replay.json()["record"]["id"]).count(),
            1,
        )

    def test_revisions_are_append_only(self) -> None:
        record = self._create()
        bind_tenant(self.organization)
        revision = RecordRevision.objects.get(record_id=record["id"])
        revision.event = RecordRevision.Event.UPDATE
        with self.assertRaises(ValidationError):
            revision.save()
        with self.assertRaises(ValidationError):
            revision.delete()


class RecordRevisionIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("revision-rls-owner@example.com", self.password)
        self.employee = _activate_user("revision-rls-employee@example.com", self.password)
        with transaction.atomic():
            self.organization = provision_organization(
                actor=self.owner,
                name="Revision RLS Org",
                slug="revision-rls-org",
            )
            bind_tenant(self.organization)
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=self.employee.email,
                role=Membership.Role.MEMBER,
            )
            accept_invitation(
                actor=self.employee,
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
                required=True,
            )
            seed_default_field_permissions(organization=self.organization, field=self.title)
            self.schema_version = EntityVersion.objects.create(
                organization=self.organization,
                entity=self.entity,
                sequence=1,
                schema={"alias": "request", "fields": []},
                checksum="sha256:revision-rls-1",
                published_by=self.owner,
                published_at=timezone.now(),
            )

    def test_runtime_table_forces_rls_and_rejects_updates(self) -> None:
        client = _csrf_client()
        _login(client, self.employee.email, self.password)
        created = client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records",
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity, pg_get_userbyid(c.relowner)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'records_recordrevision'
                """
            )
            row = cursor.fetchone()
        self.assertIsNotNone(row)
        enabled, forced, owner = row
        self.assertTrue(enabled)
        self.assertTrue(forced)
        self.assertNotEqual(owner, RUNTIME_ROLE)
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM records_recordrevision")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("BEGIN")
                cursor.execute(
                    "SELECT set_config('app.tenant_id', %s, true)",
                    [str(self.organization.id)],
                )
                cursor.execute("SELECT count(*) FROM records_recordrevision")
                self.assertEqual(cursor.fetchone()[0], 1)
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    cursor.execute("UPDATE records_recordrevision SET event = 'update'")
                conn.rollback()
                cursor.execute("BEGIN")
                cursor.execute(
                    "SELECT set_config('app.tenant_id', %s, true)",
                    [str(self.organization.id)],
                )
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    cursor.execute("DELETE FROM records_recordrevision")
                conn.rollback()
