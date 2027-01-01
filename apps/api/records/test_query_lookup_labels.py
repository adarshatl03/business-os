from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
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


class QueryLookupLabelApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("query-label-owner@example.com", self.password)
        self.employee = _activate_user("query-label-employee@example.com", self.password)
        self.peer = _activate_user("query-label-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Label Org",
            slug="query-label-org",
        )
        bind_tenant(self.organization)
        for user in (self.employee, self.peer):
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
        self.vendor_name = EntityField.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            alias="name",
            label="Name",
            field_type=EntityField.FieldType.TEXT,
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.vendor_lookup = EntityField.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            alias="vendor",
            label="Vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.vendor_entity.id)},
        )
        self.hidden_lookup = EntityField.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            alias="secret-vendor",
            label="Secret vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.vendor_entity.id)},
        )
        for field in (self.vendor_name, self.title, self.vendor_lookup, self.hidden_lookup):
            seed_default_field_permissions(organization=self.organization, field=field)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.hidden_lookup.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        self.vendor_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:query-label-vendor-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.request_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:query-label-request-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.visible_vendor = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            schema_version=self.vendor_schema,
            data={str(self.vendor_name.id): "Acme Paper"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.hidden_vendor = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            schema_version=self.vendor_schema,
            data={str(self.vendor_name.id): "Acme Hidden"},
            created_by=self.peer,
            updated_by=self.peer,
        )
        self.request_record = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            schema_version=self.request_schema,
            data={
                str(self.title.id): "Paper",
                str(self.vendor_lookup.id): str(self.visible_vendor.id),
                str(self.hidden_lookup.id): str(self.visible_vendor.id),
            },
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.blocked_record = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            schema_version=self.request_schema,
            data={
                str(self.title.id): "Blocked",
                str(self.vendor_lookup.id): str(self.hidden_vendor.id),
            },
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_owner = _activate_user("query-label-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Query Label Other",
            slug="query-label-other",
        )
        bind_tenant(self.organization)

    def _query(self, payload: dict) -> object:
        return self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.request_entity.id}/records/query",
            payload,
            format="json",
        )

    def test_relationship_depth_returns_authorized_labels_and_hides_blocked_targets(self) -> None:
        defaulted = self._query({})
        self.assertEqual(defaulted.status_code, 200, defaulted.content)
        self.assertNotIn("lookups", defaulted.json()["items"][0])

        expanded = self._query(
            {
                "relationshipDepth": 1,
                "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
            }
        )
        self.assertEqual(expanded.status_code, 200, expanded.content)
        items = {item["id"]: item for item in expanded.json()["items"]}
        labeled = items[str(self.request_record.id)]
        self.assertEqual(
            labeled["lookups"][str(self.vendor_lookup.id)],
            {"id": str(self.visible_vendor.id), "label": "Acme Paper", "missing": False},
        )
        self.assertNotIn(str(self.hidden_lookup.id), labeled["data"])
        self.assertNotIn(str(self.hidden_lookup.id), labeled["lookups"])
        blocked = items[str(self.blocked_record.id)]
        self.assertEqual(
            blocked["lookups"][str(self.vendor_lookup.id)],
            {"id": str(self.hidden_vendor.id), "label": None, "missing": True},
        )
        self.assertNotIn("Acme Hidden", expanded.content.decode())

        foreign = self.employee_client.post(
            f"/api/v1/organizations/{self.other_org.id}/entities/"
            f"{self.request_entity.id}/records/query",
            {"relationshipDepth": 1},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
