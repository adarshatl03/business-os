from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, PermissionPolicy, Role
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


class RecordExportApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("export-owner@example.com", self.password)
        self.builder = _activate_user("export-builder@example.com", self.password)
        self.employee = _activate_user("export-employee@example.com", self.password)
        self.peer = _activate_user("export-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Export Org",
            slug="export-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.builder, self.employee, self.peer):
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
            f"{memberships[self.builder.email].id}/roles",
            {"roleKey": "builder"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{memberships[self.builder.email].id}/roles/employee",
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
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.title)
        seed_default_field_permissions(organization=self.organization, field=self.salary)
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
            action="record.export",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": "own"},
        )
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:export-api-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.own = self._record(
            self.employee,
            {str(self.title.id): "Paper", str(self.salary.id): "hidden-own"},
        )
        self.formula = self._record(
            self.employee,
            {str(self.title.id): "=CMD", str(self.salary.id): "hidden-formula"},
        )
        self.peer_record = self._record(
            self.peer,
            {str(self.title.id): "Pens", str(self.salary.id): "hidden-peer"},
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        self.other_owner = _activate_user("export-tenant-b@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Export Other",
            slug="export-other",
        )
        bind_tenant(self.organization)

    def _record(self, actor: User, data: dict) -> EntityRecord:
        return EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data=data,
            created_by=actor,
            updated_by=actor,
        )

    def _export_url(self, entity_id=None, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}"
            f"/entities/{entity_id or self.entity.id}/records/export"
        )

    def _download(self, export_id: str):
        return self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{export_id}/download"
        )

    def test_all_export_masks_hidden_fields_and_own_scope(self) -> None:
        created = self.employee_client.post(self._export_url(), {"mode": "all"}, format="json")
        self.assertEqual(created.status_code, 202, created.content)
        payload = created.json()
        self.assertEqual(payload["status"], "succeeded")
        self.assertEqual(payload["rowCount"], 2)
        exported = self._download(payload["id"])
        self.assertEqual(exported.status_code, 200, exported.content)
        self.assertEqual(exported["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment;", exported["Content-Disposition"])
        self.assertEqual(exported["X-Content-Type-Options"], "nosniff")
        body = exported.content.decode()
        self.assertIn("recordId", body)
        self.assertIn(str(self.title.id), body)
        self.assertNotIn(str(self.salary.id), body)
        self.assertNotIn("hidden-own", body)
        self.assertIn(str(self.own.id), body)
        self.assertNotIn(str(self.peer_record.id), body)
        self.assertIn("'=CMD", body)
        self.assertNotRegex(body, r"(^|,)=CMD")
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(organization=self.organization).count(), 3)

    def test_filtered_and_selected_export_use_query_scope(self) -> None:
        filtered = self.employee_client.post(
            self._export_url(),
            {
                "mode": "filtered",
                "query": {
                    "filter": {
                        "op": "eq",
                        "left": {"fieldId": str(self.title.id)},
                        "right": {"type": "text", "value": "Paper"},
                    }
                },
            },
            format="json",
        )
        self.assertEqual(filtered.status_code, 202, filtered.content)
        filtered_download = self._download(filtered.json()["id"])
        self.assertEqual(filtered_download.status_code, 200, filtered_download.content)
        filtered_body = filtered_download.content.decode()
        self.assertIn(str(self.own.id), filtered_body)
        self.assertNotIn(str(self.formula.id), filtered_body)
        selected = self.employee_client.post(
            self._export_url(),
            {"mode": "selected", "recordIds": [str(self.formula.id)]},
            format="json",
        )
        self.assertEqual(selected.status_code, 202, selected.content)
        selected_download = self._download(selected.json()["id"])
        self.assertEqual(selected_download.status_code, 200, selected_download.content)
        selected_body = selected_download.content.decode()
        self.assertIn(str(self.formula.id), selected_body)
        self.assertNotIn(str(self.own.id), selected_body)
        hidden_filter = self.employee_client.post(
            self._export_url(),
            {
                "mode": "filtered",
                "query": {
                    "filter": {
                        "op": "eq",
                        "left": {"fieldId": str(self.salary.id)},
                        "right": {"type": "text", "value": "hidden-own"},
                    }
                },
            },
            format="json",
        )
        self.assertEqual(hidden_filter.status_code, 400, hidden_filter.content)
        self.assertNotIn(str(self.salary.id), hidden_filter.content.decode())

    def test_export_denies_ungranted_roles_and_foreign_ids(self) -> None:
        owner = self.owner_client.post(self._export_url(), {"mode": "all"}, format="json")
        self.assertEqual(owner.status_code, 403, owner.content)
        builder = self.builder_client.post(self._export_url(), {"mode": "all"}, format="json")
        self.assertEqual(builder.status_code, 403, builder.content)
        peer = self.employee_client.post(
            self._export_url(),
            {"mode": "selected", "recordIds": [str(self.peer_record.id)]},
            format="json",
        )
        self.assertEqual(peer.status_code, 404, peer.content)
        foreign = self.employee_client.post(
            self._export_url(organization_id=self.other_org.id),
            {"mode": "all"},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().post(self._export_url(), {"mode": "all"}, format="json")
        self.assertEqual(anonymous.status_code, 401, anonymous.content)
        csrf_headers = dict(self.employee_client._credentials)
        self.employee_client.credentials()
        missing_csrf = self.employee_client.post(
            self._export_url(),
            {"mode": "all"},
            format="json",
        )
        self.employee_client.credentials(**csrf_headers)
        self.assertEqual(missing_csrf.status_code, 403, missing_csrf.content)

    @override_settings(EXPORT_MAX_ROWS=1)
    def test_export_caps_large_result_sets(self) -> None:
        exported = self.employee_client.post(self._export_url(), {"mode": "all"}, format="json")
        self.assertEqual(exported.status_code, 400, exported.content)
        self.assertIn(b"limited to 1 records", exported.content)
        selected = self.employee_client.post(
            self._export_url(),
            {
                "mode": "selected",
                "recordIds": [str(self.own.id), str(self.formula.id)],
            },
            format="json",
        )
        self.assertEqual(selected.status_code, 400, selected.content)
