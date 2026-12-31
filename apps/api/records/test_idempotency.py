from concurrent.futures import ThreadPoolExecutor

from django.core import mail
from django.core.cache import cache
from django.db import connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from audit.models import AuditEvent
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, PermissionPolicy, Role
from records.models import EntityRecord, IdempotencyReceipt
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


class EntityRecordIdempotencyTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("idempotency-owner@example.com", self.password)
        self.employee = _activate_user("idempotency-employee@example.com", self.password)
        self.other_employee = _activate_user("idempotency-other@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Idempotency Org",
            slug="idempotency-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.employee, self.other_employee):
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
        self.employee_membership = memberships[self.employee.email]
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
            checksum="sha256:idempotency-1",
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
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_client = _csrf_client()
        _login(self.other_client, self.other_employee.email, self.password)
        self.other_owner = _activate_user("idempotency-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Idempotency Other",
            slug="idempotency-other",
        )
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
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_application = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        self.other_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_application,
            name="Request",
            alias="request",
        )
        self.other_title = EntityField.objects.create(
            organization=self.other_org,
            entity=self.other_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        seed_default_field_permissions(organization=self.other_org, field=self.other_title)
        self.other_schema = EntityVersion.objects.create(
            organization=self.other_org,
            entity=self.other_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:idempotency-other-1",
            published_by=self.other_owner,
            published_at=timezone.now(),
        )
        bind_tenant(self.organization)

    def _collection_url(self, organization_id=None, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records"
        )

    def _detail_url(self, record_id) -> str:  # type: ignore[no-untyped-def]
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def _create(
        self,
        *,
        title: str = "Paper",
        key: str | None = "create-key-1",
        client=None,
        organization_id=None,
        entity_id=None,
        schema_version_id=None,
        title_field=None,
    ):  # type: ignore[no-untyped-def]
        headers = {}
        if key is not None:
            headers["HTTP_IDEMPOTENCY_KEY"] = key
        field = title_field or self.title
        return (client or self.employee_client).post(
            self._collection_url(organization_id, entity_id),
            {
                "schemaVersionId": str(schema_version_id or self.schema_version.id),
                "data": {str(field.id): title},
            },
            format="json",
            **headers,
        )

    def test_create_requires_a_valid_idempotency_key(self) -> None:
        missing = self._create(key=None)
        self.assertEqual(missing.status_code, 400, missing.content)
        self.assertEqual(missing.json()["error"]["code"], "VALIDATION_FAILED")
        self.assertEqual(missing.json()["error"]["fields"][0]["field"], "Idempotency-Key")
        invalid = self._create(key="short")
        self.assertEqual(invalid.status_code, 400, invalid.content)
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)

    def test_replay_returns_the_same_record_without_new_effects(self) -> None:
        first = self._create(key="replay-key-1")
        self.assertEqual(first.status_code, 201, first.content)
        record_id = first.json()["record"]["id"]
        number = first.json()["record"]["data"][str(self.number.id)]
        replay = self._create(key="replay-key-1")
        self.assertEqual(replay.status_code, 201, replay.content)
        self.assertEqual(replay.json()["record"]["id"], record_id)
        self.assertEqual(replay.json()["record"]["data"][str(self.number.id)], number)
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
            1,
        )
        self.assertEqual(
            AuditEvent.objects.filter(target_id=record_id, event="record.create").count(),
            1,
        )
        self.assertEqual(
            IdempotencyReceipt.objects.filter(key="replay-key-1").count(),
            1,
        )

    def test_incompatible_payload_reuse_is_rejected(self) -> None:
        first = self._create(title="Paper", key="reuse-key-1")
        self.assertEqual(first.status_code, 201, first.content)
        conflict = self._create(title="Ink", key="reuse-key-1")
        self.assertEqual(conflict.status_code, 409, conflict.content)
        self.assertEqual(conflict.json()["error"]["code"], "IDEMPOTENCY_KEY_REUSED")
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 1)
        stored = EntityRecord.objects.get(pk=first.json()["record"]["id"])
        self.assertEqual(stored.data[str(self.title.id)], "Paper")

    def test_failed_create_does_not_store_a_receipt(self) -> None:
        invalid = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper", str(self.number.id): "PR-9999"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="retry-key-1",
        )
        self.assertEqual(invalid.status_code, 400, invalid.content)
        created = self._create(title="Paper", key="retry-key-1")
        self.assertEqual(created.status_code, 201, created.content)
        bind_tenant(self.organization)
        self.assertEqual(IdempotencyReceipt.objects.filter(key="retry-key-1").count(), 1)

    def test_key_scope_is_per_actor_and_tenant(self) -> None:
        first = self._create(title="Paper", key="shared-key-1")
        self.assertEqual(first.status_code, 201, first.content)
        other_actor = self._create(title="Ink", key="shared-key-1", client=self.other_client)
        self.assertEqual(other_actor.status_code, 201, other_actor.content)
        self.assertNotEqual(other_actor.json()["record"]["id"], first.json()["record"]["id"])
        switched = self.employee_client.post(
            f"/api/v1/organizations/{self.other_org.id}/switch",
            {},
            format="json",
        )
        self.assertEqual(switched.status_code, 200, switched.content)
        foreign = self._create(
            title="Clip",
            key="shared-key-1",
            organization_id=self.other_org.id,
            entity_id=self.other_entity.id,
            schema_version_id=self.other_schema.id,
            title_field=self.other_title,
        )
        self.assertEqual(foreign.status_code, 201, foreign.content)
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 2)

    def test_replay_rechecks_authorization_and_current_field_masks(self) -> None:
        created = self._create(key="authz-key-1")
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        FieldPermission.objects.filter(
            organization=self.organization,
            field_id=self.title.id,
            role__key="employee",
        ).update(access=FieldPermission.Access.HIDDEN)
        replay = self._create(key="authz-key-1")
        self.assertEqual(replay.status_code, 201, replay.content)
        self.assertEqual(replay.json()["record"]["id"], record_id)
        self.assertNotIn(str(self.title.id), replay.json()["record"]["data"])
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.employee_membership.id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        denied = self._create(key="authz-key-1")
        self.assertEqual(denied.status_code, 403, denied.content)

    def test_replay_of_a_deleted_record_is_not_found(self) -> None:
        created = self._create(key="deleted-key-1")
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        deleted = self.employee_client.delete(
            self._detail_url(record_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        replay = self._create(key="deleted-key-1")
        self.assertEqual(replay.status_code, 404, replay.content)


class RecordIdempotencyIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("idempotency-rls-owner@example.com", self.password)
        self.employee = _activate_user("idempotency-rls-employee@example.com", self.password)
        with transaction.atomic():
            self.organization = provision_organization(
                actor=self.owner,
                name="Idempotency RLS Org",
                slug="idempotency-rls-org",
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
                checksum="sha256:idempotency-rls-1",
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
                WHERE n.nspname = 'public' AND c.relname = 'records_idempotencyreceipt'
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
                cursor.execute("SELECT count(*) FROM records_idempotencyreceipt")
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_concurrent_same_key_creates_one_record(self) -> None:
        def _create() -> tuple[int, str | None]:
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
                        "data": {str(self.title.id): "Paper"},
                    },
                    format="json",
                    HTTP_IDEMPOTENCY_KEY="race-key-01",
                )
                record_id = None
                if response.status_code == 201:
                    record_id = response.json()["record"]["id"]
                return response.status_code, record_id
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: _create(), range(2)))

        self.assertEqual(sorted(status for status, _record_id in results), [201, 201])
        record_ids = {record_id for _status, record_id in results}
        self.assertEqual(len(record_ids), 1)
        with transaction.atomic():
            bind_tenant(self.organization)
            self.assertEqual(
                EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
                1,
            )
            self.assertEqual(IdempotencyReceipt.objects.filter(key="race-key-01").count(), 1)
