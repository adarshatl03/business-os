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
from policy.models import FieldPermission, PermissionPolicy, Role
from records.models import EntityRecord, RecordRevision, RecordUniqueValue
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


class RecordIntegrityApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("integrity-owner@example.com", self.password)
        self.employee = _activate_user("integrity-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Integrity Org",
            slug="integrity-org",
        )
        bind_tenant(self.organization)
        self.organization.timezone = "Asia/Kolkata"
        self.organization.save(update_fields=["timezone", "updated_at"])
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
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            required=True,
            configuration={"maxValue": "100000.00"},
        )
        self.needed_on = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="needed-on",
            label="Needed on",
            field_type=EntityField.FieldType.DATE,
        )
        self.needed_at = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="needed-at",
            label="Needed at",
            field_type=EntityField.FieldType.DATETIME,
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
        for field in (
            self.vendor_name,
            self.title,
            self.code,
            self.amount,
            self.needed_on,
            self.needed_at,
            self.salary,
            self.vendor_lookup,
        ):
            seed_default_field_permissions(organization=self.organization, field=field)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.salary.id,
        ).update(access=FieldPermission.Access.HIDDEN)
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
        self.vendor_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:integrity-vendor-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:integrity-request-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_owner = _activate_user("integrity-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Integrity Other",
            slug="integrity-other",
        )
        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_app = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        other_vendor_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_app,
            name="Vendor",
            alias="vendor",
        )
        other_schema = EntityVersion.objects.create(
            organization=self.other_org,
            entity=other_vendor_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:integrity-other-1",
            published_by=self.other_owner,
            published_at=timezone.now(),
        )
        self.foreign_vendor = EntityRecord.objects.create(
            organization=self.other_org,
            entity=other_vendor_entity,
            schema_version=other_schema,
            data={},
            created_by=self.other_owner,
            updated_by=self.other_owner,
        )
        bind_tenant(self.organization)

    def _collection_url(self, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records"
        )

    def _detail_url(self, record_id) -> str:  # type: ignore[no-untyped-def]
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def _valid_data(self, **overrides):  # type: ignore[no-untyped-def]
        payload = {
            str(self.title.id): "Paper",
            str(self.amount.id): "60000.00",
        }
        payload.update(overrides)
        return payload

    def _create(self, data=None):  # type: ignore[no-untyped-def]
        return self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": self._valid_data() if data is None else data,
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def test_required_fields_invalid_lookups_and_restricted_writes_are_rejected(self) -> None:
        omitted = self._create({str(self.amount.id): "60000.00"})
        self.assertEqual(omitted.status_code, 400, omitted.content)
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)

        missing_lookup = self._create(
            self._valid_data(**{str(self.vendor_lookup.id): str(uuid4())})
        )
        self.assertEqual(missing_lookup.status_code, 400, missing_lookup.content)
        foreign_lookup = self._create(
            self._valid_data(**{str(self.vendor_lookup.id): str(self.foreign_vendor.id)})
        )
        self.assertEqual(foreign_lookup.status_code, 400, foreign_lookup.content)
        wrong_type = self._create(self._valid_data())
        self.assertEqual(wrong_type.status_code, 201, wrong_type.content)
        wrong_lookup = self._create(
            self._valid_data(**{str(self.vendor_lookup.id): wrong_type.json()["record"]["id"]})
        )
        self.assertEqual(wrong_lookup.status_code, 400, wrong_lookup.content)

        vendor = self.employee_client.post(
            self._collection_url(self.vendor_entity.id),
            {
                "schemaVersionId": str(self.vendor_schema.id),
                "data": {str(self.vendor_name.id): "Acme"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(vendor.status_code, 201, vendor.content)
        vendor_id = vendor.json()["record"]["id"]
        deleted_vendor = self.employee_client.delete(
            self._detail_url(vendor_id),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted_vendor.status_code, 200, deleted_vendor.content)
        deleted_lookup = self._create(self._valid_data(**{str(self.vendor_lookup.id): vendor_id}))
        self.assertEqual(deleted_lookup.status_code, 400, deleted_lookup.content)

        hidden = self._create(self._valid_data(**{str(self.salary.id): "90000"}))
        self.assertEqual(hidden.status_code, 400, hidden.content)
        self.assertNotIn(str(self.salary.id), hidden.content.decode())
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
            1,
        )

    def test_decimal_and_timezone_values_persist_without_float_or_local_shift(self) -> None:
        created = self._create(
            self._valid_data(
                **{
                    str(self.amount.id): "60000.0",
                    str(self.needed_on.id): "2027-01-15",
                    str(self.needed_at.id): "2027-01-15T05:30:00+05:30",
                }
            )
        )
        self.assertEqual(created.status_code, 201, created.content)
        record = created.json()["record"]
        self.assertEqual(record["data"][str(self.amount.id)], "60000.00")
        self.assertIsInstance(record["data"][str(self.amount.id)], str)
        self.assertEqual(record["data"][str(self.needed_on.id)], "2027-01-15")
        self.assertEqual(record["data"][str(self.needed_at.id)], "2027-01-15T00:00:00Z")
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record["id"])
        self.assertEqual(stored.data[str(self.amount.id)], "60000.00")
        self.assertEqual(stored.data[str(self.needed_on.id)], "2027-01-15")
        self.assertEqual(stored.data[str(self.needed_at.id)], "2027-01-15T00:00:00Z")

        json_number = self._create(self._valid_data(**{str(self.amount.id): 60000}))
        self.assertEqual(json_number.status_code, 400, json_number.content)
        naive = self._create(self._valid_data(**{str(self.needed_at.id): "2027-01-15T00:00:00"}))
        self.assertEqual(naive.status_code, 400, naive.content)
        shifted_date = self._create(
            self._valid_data(**{str(self.needed_on.id): "2027-01-15T00:00:00Z"})
        )
        self.assertEqual(shifted_date.status_code, 400, shifted_date.content)

    def test_failed_update_rolls_back_version_unique_values_and_history(self) -> None:
        first = self._create(self._valid_data(**{str(self.code.id): "Alpha"}))
        second = self._create(self._valid_data(**{str(self.code.id): "Beta"}))
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual(second.status_code, 201, second.content)
        record_id = second.json()["record"]["id"]
        conflict = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.code.id): "Alpha"},
            },
            format="json",
        )
        self.assertEqual(conflict.status_code, 409, conflict.content)
        self.assertEqual(conflict.json()["error"]["code"], "UNIQUE_CONFLICT")
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertEqual(stored.record_version, 1)
        self.assertEqual(stored.data[str(self.code.id)], "Beta")
        self.assertTrue(
            RecordUniqueValue.objects.filter(
                record_id=record_id,
                field=self.code,
                canonical_value="Beta",
            ).exists()
        )
        self.assertFalse(
            RecordUniqueValue.objects.filter(
                record_id=record_id,
                field=self.code,
                canonical_value="Alpha",
            ).exists()
        )
        self.assertEqual(RecordRevision.objects.filter(record_id=record_id).count(), 1)


class RecordIntegrityConcurrencyTests(TransactionTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("integrity-race-owner@example.com", self.password)
        self.employee = _activate_user("integrity-race-employee@example.com", self.password)
        with transaction.atomic():
            self.organization = provision_organization(
                actor=self.owner,
                name="Integrity Race Org",
                slug="integrity-race-org",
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
                checksum="sha256:integrity-race-1",
                published_by=self.owner,
                published_at=timezone.now(),
            )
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
            self.record_id = created.json()["record"]["id"]

    def test_simultaneous_creates_and_updates_keep_independent_rows(self) -> None:
        def _create(title: str) -> int:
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
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            created = list(pool.map(_create, ["Ink", "Clip"]))
        self.assertEqual(sorted(created), [201, 201])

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
            updated = list(pool.map(_update, ["Tape", "Pin"]))
        statuses = sorted(status for status, _title in updated)
        self.assertEqual(statuses, [200, 409])
        winner = next(title for status, title in updated if status == 200)
        with transaction.atomic():
            bind_tenant(self.organization)
            self.assertEqual(
                EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
                3,
            )
            stored = EntityRecord.objects.get(pk=self.record_id)
            self.assertEqual(stored.record_version, 2)
            self.assertEqual(stored.data[str(self.title.id)], winner)
