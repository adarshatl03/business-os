from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import PermissionPolicy, Role
from records.models import EntityRecord, RecordLink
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


class LookupIntegrityApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("integrity-owner@example.com", self.password)
        self.employee = _activate_user("integrity-employee@example.com", self.password)
        self.other_employee = _activate_user("integrity-other@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Integrity Org",
            slug="integrity-org",
        )
        bind_tenant(self.organization)
        for user in (self.employee, self.other_employee):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            accept_invitation(
                actor=user,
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
        self.request_entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )
        self.node_entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Node",
            alias="node",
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
            entity=self.request_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.vendor_lookup = EntityField.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            alias="vendor",
            label="Vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.vendor_entity.id)},
        )
        self.node_name = EntityField.objects.create(
            organization=self.organization,
            entity=self.node_entity,
            alias="name",
            label="Name",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.node_parent = EntityField.objects.create(
            organization=self.organization,
            entity=self.node_entity,
            alias="parent",
            label="Parent",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.node_entity.id)},
        )
        for field in (
            self.vendor_name,
            self.title,
            self.vendor_lookup,
            self.node_name,
            self.node_parent,
        ):
            seed_default_field_permissions(organization=self.organization, field=field)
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
        self.vendor_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:integrity-vendor-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.request_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:integrity-request-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.node_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.node_entity,
            sequence=1,
            schema={"alias": "node", "fields": []},
            checksum="sha256:integrity-node-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_client = _csrf_client()
        _login(self.other_client, self.other_employee.email, self.password)

    def _collection_url(self, entity_id) -> str:  # type: ignore[no-untyped-def]
        return f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records"

    def _detail_url(self, record_id: str) -> str:
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def _create(self, client: APIClient, entity_id, schema_id, data: dict) -> dict:
        response = client.post(
            self._collection_url(entity_id),
            {"schemaVersionId": str(schema_id), "data": data},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()["record"]

    def test_restrict_blocks_delete_of_referenced_records(self) -> None:
        vendor = self._create(
            self.employee_client,
            self.vendor_entity.id,
            self.vendor_schema.id,
            {str(self.vendor_name.id): "Acme"},
        )
        request_record = self._create(
            self.employee_client,
            self.request_entity.id,
            self.request_schema.id,
            {
                str(self.title.id): "Paper",
                str(self.vendor_lookup.id): vendor["id"],
            },
        )
        blocked = self.employee_client.delete(
            self._detail_url(vendor["id"]),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(blocked.status_code, 409, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "DEPENDENCY_EXISTS")
        unset = self.employee_client.patch(
            self._detail_url(request_record["id"]),
            {
                "schemaVersionId": str(self.request_schema.id),
                "expectedRecordVersion": 1,
                "changes": {},
                "unsetFieldIds": [str(self.vendor_lookup.id)],
            },
            format="json",
        )
        self.assertEqual(unset.status_code, 200, unset.content)
        deleted = self.employee_client.delete(
            self._detail_url(vendor["id"]),
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)

    def test_lookup_cycles_are_rejected(self) -> None:
        first = self._create(
            self.employee_client,
            self.node_entity.id,
            self.node_schema.id,
            {str(self.node_name.id): "A"},
        )
        second = self._create(
            self.employee_client,
            self.node_entity.id,
            self.node_schema.id,
            {
                str(self.node_name.id): "B",
                str(self.node_parent.id): first["id"],
            },
        )
        self_link = self.employee_client.patch(
            self._detail_url(first["id"]),
            {
                "schemaVersionId": str(self.node_schema.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.node_parent.id): first["id"]},
            },
            format="json",
        )
        self.assertEqual(self_link.status_code, 400, self_link.content)
        cycle = self.employee_client.patch(
            self._detail_url(first["id"]),
            {
                "schemaVersionId": str(self.node_schema.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.node_parent.id): second["id"]},
            },
            format="json",
        )
        self.assertEqual(cycle.status_code, 400, cycle.content)
        bind_tenant(self.organization)
        self.assertFalse(
            RecordLink.objects.filter(
                source_record_id=first["id"],
                target_record_id=second["id"],
            ).exists()
        )

    def test_missing_and_unauthorized_targets_are_marked_without_leaking_values(self) -> None:
        vendor = self._create(
            self.employee_client,
            self.vendor_entity.id,
            self.vendor_schema.id,
            {str(self.vendor_name.id): "Acme"},
        )
        own_request = self._create(
            self.employee_client,
            self.request_entity.id,
            self.request_schema.id,
            {
                str(self.title.id): "Paper",
                str(self.vendor_lookup.id): vendor["id"],
            },
        )
        visible = self.employee_client.get(self._detail_url(own_request["id"]))
        self.assertEqual(visible.status_code, 200, visible.content)
        self.assertEqual(
            visible.json()["record"]["lookups"][str(self.vendor_lookup.id)],
            {"recordId": vendor["id"], "missing": False},
        )

        other_request = self._create(
            self.other_client,
            self.request_entity.id,
            self.request_schema.id,
            {
                str(self.title.id): "Ink",
                str(self.vendor_lookup.id): vendor["id"],
            },
        )
        hidden = self.other_client.get(self._detail_url(other_request["id"]))
        self.assertEqual(hidden.status_code, 200, hidden.content)
        hidden_lookup = hidden.json()["record"]["lookups"][str(self.vendor_lookup.id)]
        self.assertEqual(hidden_lookup["missing"], True)
        self.assertNotIn("Acme", hidden.content.decode())

        bind_tenant(self.organization)
        EntityRecord.objects.filter(pk=vendor["id"]).update(deleted_at=timezone.now())
        missing = self.employee_client.get(self._detail_url(own_request["id"]))
        self.assertEqual(missing.status_code, 200, missing.content)
        self.assertEqual(
            missing.json()["record"]["lookups"][str(self.vendor_lookup.id)]["missing"],
            True,
        )
