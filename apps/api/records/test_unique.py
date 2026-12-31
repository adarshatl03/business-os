from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.db import IntegrityError, connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import PermissionPolicy, Role
from records.models import EntityRecord, RecordUniqueValue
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


_UNSET = object()


class RecordUniqueApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("unique-owner@example.com", self.password)
        self.employee = _activate_user("unique-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Unique Org",
            slug="unique-org",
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
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            unique=True,
            configuration={"maxValue": "100000.00"},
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
        for field in (self.title, self.code, self.amount, self.record_id):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:unique-request-1",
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
        self.other_owner = _activate_user("unique-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Unique Other",
            slug="unique-other",
        )
        bind_tenant(self.organization)

    def _collection_url(self, organization_id=None, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records"
        )

    def _detail_url(self, record_id) -> str:  # type: ignore[no-untyped-def]
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def _create(self, *, title: str, code=_UNSET, amount=_UNSET, client=None):  # type: ignore[no-untyped-def]
        payload = {str(self.title.id): title}
        if code is not _UNSET:
            payload[str(self.code.id)] = code
        if amount is not _UNSET:
            payload[str(self.amount.id)] = amount
        return (client or self.employee_client).post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": payload},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def test_duplicate_normalized_unique_values_are_rejected(self) -> None:
        created = self._create(title="Paper", code="  Alpha  ", amount="10.00")
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        self.assertTrue(
            RecordUniqueValue.objects.filter(
                record_id=record_id,
                field=self.code,
                canonical_value="Alpha",
            ).exists()
        )
        self.assertTrue(
            RecordUniqueValue.objects.filter(
                record_id=record_id,
                field=self.amount,
                canonical_value="10.00",
            ).exists()
        )
        self.assertTrue(
            RecordUniqueValue.objects.filter(
                record_id=record_id,
                field=self.record_id,
                canonical_value=record_id,
            ).exists()
        )

        duplicate = self._create(title="Ink", code="Alpha", amount="11.00")
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")
        self.assertNotIn("Alpha", duplicate.content.decode())
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(deleted_at__isnull=True).count(), 1)

        case_ok = self._create(title="Folder", code="alpha", amount="12.00")
        self.assertEqual(case_ok.status_code, 201, case_ok.content)

        amount_conflict = self._create(title="Clip", code="Beta", amount="10.00")
        self.assertEqual(amount_conflict.status_code, 409, amount_conflict.content)
        self.assertEqual(amount_conflict.json()["error"]["code"], "UNIQUE_CONFLICT")

    def test_missing_null_and_blank_optional_unique_values_do_not_collide(self) -> None:
        first = self._create(title="Paper")
        self.assertEqual(first.status_code, 201, first.content)
        second = self._create(title="Ink")
        self.assertEqual(second.status_code, 201, second.content)
        null_code = self._create(title="Clip", code=None)
        self.assertEqual(null_code.status_code, 201, null_code.content)
        blank = self._create(title="Tape", code="")
        self.assertEqual(blank.status_code, 201, blank.content)
        blank_again = self._create(title="Pin", code="")
        self.assertEqual(blank_again.status_code, 201, blank_again.content)

        occupied = self._create(title="Staple", code="Gamma")
        self.assertEqual(occupied.status_code, 201, occupied.content)
        unset = self.employee_client.patch(
            self._detail_url(occupied.json()["record"]["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {},
                "unsetFieldIds": [str(self.code.id)],
            },
            format="json",
        )
        self.assertEqual(unset.status_code, 200, unset.content)
        reuse = self._create(title="Clamp", code="Gamma")
        self.assertEqual(reuse.status_code, 201, reuse.content)

    def test_soft_delete_releases_unique_reservations(self) -> None:
        created = self._create(title="Paper", code="Delta")
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        deleted = self.employee_client.delete(
            self._detail_url(record_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        bind_tenant(self.organization)
        self.assertFalse(RecordUniqueValue.objects.filter(record_id=record_id).exists())
        reused = self._create(title="Ink", code="Delta")
        self.assertEqual(reused.status_code, 201, reused.content)

    def test_update_to_occupied_unique_value_is_rejected(self) -> None:
        first = self._create(title="Paper", code="Echo")
        second = self._create(title="Ink", code="Foxtrot")
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual(second.status_code, 201, second.content)
        conflict = self.employee_client.patch(
            self._detail_url(second.json()["record"]["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.code.id): "Echo"},
            },
            format="json",
        )
        self.assertEqual(conflict.status_code, 409, conflict.content)
        self.assertEqual(conflict.json()["error"]["code"], "UNIQUE_CONFLICT")
        same = self.employee_client.patch(
            self._detail_url(first.json()["record"]["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Renamed"},
            },
            format="json",
        )
        self.assertEqual(same.status_code, 200, same.content)

    def test_same_unique_value_is_allowed_in_another_tenant(self) -> None:
        created = self._create(title="Paper", code="Shared")
        self.assertEqual(created.status_code, 201, created.content)

        bind_tenant(self.other_org)
        invitation = issue_invitation(
            actor=self.other_owner,
            organization=self.other_org,
            email=self.employee.email,
            role=Membership.Role.MEMBER,
        )
        accept_invitation(
            actor=self.employee,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.other_org)
        workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        application = Application.objects.create(
            organization=self.other_org,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        entity = Entity.objects.create(
            organization=self.other_org,
            application=application,
            name="Request",
            alias="request",
        )
        title = EntityField.objects.create(
            organization=self.other_org,
            entity=entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        code = EntityField.objects.create(
            organization=self.other_org,
            entity=entity,
            alias="code",
            label="Code",
            field_type=EntityField.FieldType.TEXT,
            unique=True,
        )
        seed_default_field_permissions(organization=self.other_org, field=title)
        seed_default_field_permissions(organization=self.other_org, field=code)
        schema_version = EntityVersion.objects.create(
            organization=self.other_org,
            entity=entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:unique-other-1",
            published_by=self.other_owner,
            published_at=timezone.now(),
        )
        other_client = _csrf_client()
        _login(other_client, self.employee.email, self.password)
        switched = other_client.post(
            f"/api/v1/organizations/{self.other_org.id}/switch",
            {},
            format="json",
        )
        self.assertEqual(switched.status_code, 200, switched.content)
        foreign = other_client.post(
            self._collection_url(self.other_org.id, entity.id),
            {
                "schemaVersionId": str(schema_version.id),
                "data": {str(title.id): "Paper", str(code.id): "Shared"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(foreign.status_code, 201, foreign.content)

    def test_composite_fk_rejects_mismatched_entity_record(self) -> None:
        created = self._create(title="Paper", code="Hotel")
        self.assertEqual(created.status_code, 201, created.content)
        bind_tenant(self.organization)
        other_entity = Entity.objects.create(
            organization=self.organization,
            application=self.entity.application,
            name="Vendor",
            alias="vendor",
        )
        with self.assertRaises(IntegrityError):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO records_recorduniquevalue (
                        id, organization_id, entity_id, field_id, record_id,
                        canonical_value, created_at, updated_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, NOW(), NOW()
                    )
                    """,
                    [
                        str(uuid4()),
                        str(self.organization.id),
                        str(other_entity.id),
                        str(self.code.id),
                        created.json()["record"]["id"],
                        "India",
                    ],
                )


class RecordUniqueIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("unique-rls-owner@example.com", self.password)
        self.employee = _activate_user("unique-rls-employee@example.com", self.password)
        with transaction.atomic():
            self.organization = provision_organization(
                actor=self.owner,
                name="Unique RLS Org",
                slug="unique-rls-org",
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
            for field in (self.title, self.code):
                seed_default_field_permissions(organization=self.organization, field=field)
            self.schema_version = EntityVersion.objects.create(
                organization=self.organization,
                entity=self.entity,
                sequence=1,
                schema={"alias": "request", "fields": []},
                checksum="sha256:unique-rls-1",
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
                WHERE n.nspname = 'public' AND c.relname = 'records_recorduniquevalue'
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
                cursor.execute("SELECT count(*) FROM records_recorduniquevalue")
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_concurrent_duplicate_unique_value_allows_one_insert(self) -> None:
        def _create() -> int:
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
                        "data": {str(self.title.id): "Paper", str(self.code.id): "Race"},
                    },
                    format="json",
                    HTTP_IDEMPOTENCY_KEY=str(uuid4()),
                )
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: _create(), range(2)))

        self.assertEqual(sorted(results), [201, 409])
        with transaction.atomic():
            bind_tenant(self.organization)
            self.assertEqual(
                EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
                1,
            )
            self.assertEqual(
                RecordUniqueValue.objects.filter(field=self.code, canonical_value="Race").count(),
                1,
            )
