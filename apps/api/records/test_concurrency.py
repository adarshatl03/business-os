from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.db import connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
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


class RecordConcurrencyApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("concurrency-owner@example.com", self.password)
        self.employee = _activate_user("concurrency-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Concurrency Org",
            slug="concurrency-org",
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
            checksum="sha256:concurrency-request-1",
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
        self.assertEqual(created["ETag"], '"record-1"')
        return created.json()["record"]

    def test_etag_and_if_match_protect_updates_and_deletes(self) -> None:
        record = self._create()
        detail = self.employee_client.get(self._detail_url(record["id"]))
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail["ETag"], '"record-1"')

        missing = self.employee_client.patch(
            self._detail_url(record["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "changes": {str(self.title.id): "Ink"},
            },
            format="json",
        )
        self.assertEqual(missing.status_code, 400, missing.content)

        mismatch = self.employee_client.patch(
            self._detail_url(record["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Ink"},
            },
            format="json",
            HTTP_IF_MATCH='"record-2"',
        )
        self.assertEqual(mismatch.status_code, 400, mismatch.content)

        updated = self.employee_client.patch(
            self._detail_url(record["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "changes": {str(self.title.id): "Ink"},
            },
            format="json",
            HTTP_IF_MATCH='"record-1"',
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated["ETag"], '"record-2"')
        self.assertEqual(updated.json()["record"]["data"][str(self.title.id)], "Ink")

        stale = self.employee_client.patch(
            self._detail_url(record["id"]),
            {
                "schemaVersionId": str(self.schema_version.id),
                "changes": {str(self.title.id): "Stale"},
            },
            format="json",
            HTTP_IF_MATCH='"record-1"',
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "RECORD_VERSION_CONFLICT")
        unchanged = self.employee_client.get(self._detail_url(record["id"]))
        self.assertEqual(unchanged.json()["record"]["data"][str(self.title.id)], "Ink")
        self.assertEqual(unchanged.json()["record"]["recordVersion"], 2)

        deleted = self.employee_client.delete(
            self._detail_url(record["id"]),
            HTTP_IF_MATCH='"record-2"',
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        self.assertEqual(deleted["ETag"], '"record-3"')


class RecordConcurrencyIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("concurrency-race-owner@example.com", self.password)
        self.employee = _activate_user("concurrency-race-employee@example.com", self.password)
        with transaction.atomic():
            self.organization = provision_organization(
                actor=self.owner,
                name="Concurrency Race Org",
                slug="concurrency-race-org",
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
                checksum="sha256:concurrency-race-1",
                published_by=self.owner,
                published_at=timezone.now(),
            )
            client = _csrf_client()
            _login(client, self.employee.email, self.password)
            created = client.post(
                (f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records"),
                {
                    "schemaVersionId": str(self.schema_version.id),
                    "data": {str(self.title.id): "Paper"},
                },
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(uuid4()),
            )
            self.assertEqual(created.status_code, 201, created.content)
            self.record_id = created.json()["record"]["id"]

    def test_concurrent_updates_allow_one_success(self) -> None:
        def _update(title: str) -> tuple[int, str]:
            try:
                client = _csrf_client()
                _login(client, self.employee.email, self.password)
                response = client.patch(
                    f"/api/v1/organizations/{self.organization.id}/records/{self.record_id}",
                    {
                        "schemaVersionId": str(self.schema_version.id),
                        "expectedRecordVersion": 1,
                        "changes": {str(self.title.id): title},
                    },
                    format="json",
                )
                return response.status_code, title
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(_update, ["Ink", "Clip"]))

        statuses = sorted(status for status, _title in results)
        self.assertEqual(statuses, [200, 409])
        winner = next(title for status, title in results if status == 200)
        with transaction.atomic():
            bind_tenant(self.organization)
            stored = EntityRecord.objects.get(pk=self.record_id)
            self.assertEqual(stored.record_version, 2)
            self.assertEqual(stored.data[str(self.title.id)], winner)
