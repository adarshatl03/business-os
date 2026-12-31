from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.db import connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import PermissionPolicy, Role
from records.models import EntityRecord, RecordSequence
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


class RecordSequenceApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("sequence-owner@example.com", self.password)
        self.employee = _activate_user("sequence-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Sequence Org",
            slug="sequence-org",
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
        self.code = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="code",
            label="Code",
            field_type=EntityField.FieldType.TEXT,
            unique=True,
        )
        self.number = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="request-number",
            label="Request number",
            field_type=EntityField.FieldType.AUTO_NUMBER,
            read_only=True,
            unique=True,
            configuration={"prefix": "PR-", "pad": 4},
        )
        for field in (self.title, self.code, self.number):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:sequence-request-1",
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

    def _collection_url(self) -> str:
        return f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records"

    def _detail_url(self, record_id) -> str:  # type: ignore[no-untyped-def]
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def _create(self, title: str, code: str | None = None):  # type: ignore[no-untyped-def]
        payload = {str(self.title.id): title}
        if code is not None:
            payload[str(self.code.id)] = code
        return self.employee_client.post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": payload},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def test_create_assigns_monotonic_auto_numbers_and_preserves_them_on_update(self) -> None:
        first = self._create("Paper", "Alpha")
        second = self._create("Ink", "Beta")
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual(second.status_code, 201, second.content)
        self.assertEqual(first.json()["record"]["data"][str(self.number.id)], "PR-0001")
        self.assertEqual(second.json()["record"]["data"][str(self.number.id)], "PR-0002")

        updated = self.employee_client.patch(
            self._detail_url(first.json()["record"]["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Renamed"},
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["record"]["data"][str(self.number.id)], "PR-0001")

        client_write = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Clip", str(self.number.id): "PR-9999"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(client_write.status_code, 400, client_write.content)

    def test_failed_create_rolls_back_sequence_and_deleted_numbers_are_not_reused(self) -> None:
        first = self._create("Paper", "Alpha")
        self.assertEqual(first.status_code, 201, first.content)
        duplicate = self._create("Ink", "Alpha")
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        second = self._create("Clip", "Beta")
        self.assertEqual(second.status_code, 201, second.content)
        self.assertEqual(second.json()["record"]["data"][str(self.number.id)], "PR-0002")

        deleted = self.employee_client.delete(
            self._detail_url(first.json()["record"]["id"]),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        third = self._create("Tape", "Gamma")
        self.assertEqual(third.status_code, 201, third.content)
        self.assertEqual(third.json()["record"]["data"][str(self.number.id)], "PR-0003")
        bind_tenant(self.organization)
        sequence = RecordSequence.objects.get(entity=self.entity, field=self.number)
        self.assertEqual(sequence.next_value, 4)


class RecordSequenceIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("sequence-rls-owner@example.com", self.password)
        self.employee = _activate_user("sequence-rls-employee@example.com", self.password)
        with transaction.atomic():
            self.organization = provision_organization(
                actor=self.owner,
                name="Sequence RLS Org",
                slug="sequence-rls-org",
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
            self.number = EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="request-number",
                label="Request number",
                field_type=EntityField.FieldType.AUTO_NUMBER,
                read_only=True,
                unique=True,
                configuration={"prefix": "PR-", "pad": 4},
            )
            for field in (self.title, self.number):
                seed_default_field_permissions(organization=self.organization, field=field)
            self.schema_version = EntityVersion.objects.create(
                organization=self.organization,
                entity=self.entity,
                sequence=1,
                schema={"alias": "request", "fields": []},
                checksum="sha256:sequence-rls-1",
                published_by=self.owner,
                published_at=timezone.now(),
            )

    def test_runtime_table_forces_rls(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity, pg_get_userbyid(c.relowner)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'records_recordsequence'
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
                cursor.execute("SELECT count(*) FROM records_recordsequence")
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_concurrent_creates_allocate_distinct_auto_numbers(self) -> None:
        def _create(title: str) -> tuple[int, str | None]:
            try:
                client = _csrf_client()
                _login(client, self.employee.email, self.password)
                response = client.post(
                    (
                        f"/api/v1/organizations/{self.organization.id}/entities/"
                        f"{self.entity.id}/records"
                    ),
                    {
                        "schemaVersionId": str(self.schema_version.id),
                        "data": {str(self.title.id): title},
                    },
                    format="json",
                    HTTP_IDEMPOTENCY_KEY=str(uuid4()),
                )
                number = None
                if response.status_code == 201:
                    number = response.json()["record"]["data"][str(self.number.id)]
                return response.status_code, number
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(_create, ["Paper", "Ink"]))

        self.assertEqual(sorted(status for status, _number in results), [201, 201])
        numbers = sorted(number for _status, number in results if number is not None)
        self.assertEqual(numbers, ["PR-0001", "PR-0002"])
        with transaction.atomic():
            bind_tenant(self.organization)
            self.assertEqual(
                EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
                2,
            )
            sequence = RecordSequence.objects.get(entity=self.entity, field=self.number)
            self.assertEqual(sequence.next_value, 3)
