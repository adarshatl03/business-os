from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from entities.models import Entity, EntityField
from identity.models import User
from policy.models import FieldPermission, PermissionPolicy, Role
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant
from views.services import create_view, replace_view_draft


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


class ViewRuntimeApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("view-runtime-owner@example.com", self.password)
        self.builder = _activate_user("view-runtime-builder@example.com", self.password)
        self.employee = _activate_user("view-runtime-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="View Runtime Org",
            slug="view-runtime-org",
        )
        bind_tenant(self.organization)
        for user in (self.builder, self.employee):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            membership = accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            if user == self.builder:
                self.builder_membership = membership
            bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.builder_membership.id}/roles",
            {"roleKey": "builder"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.builder_membership.id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        created = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            {"name": "Requests"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.application_id = created.json()["application"]["id"]
        self.draft_revision = created.json()["application"]["draftRevision"]
        self.other_owner = _activate_user("view-runtime-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="View Runtime Other",
            slug="view-runtime-other",
        )

    def _runtime_url(self, view_id: str) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/views/{view_id}/runtime"
        )

    def _publish_view(self, *, hide_amount: bool = False, filter_amount: bool = False) -> str:
        entity = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(entity.status_code, 201, entity.content)
        self.draft_revision = entity.json()["draftRevision"]
        entity_id = entity.json()["entity"]["id"]
        title = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Title",
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(title.status_code, 201, title.content)
        self.draft_revision = title.json()["draftRevision"]
        title_id = title.json()["field"]["id"]
        amount = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Amount",
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(amount.status_code, 201, amount.content)
        self.draft_revision = amount.json()["draftRevision"]
        amount_id = amount.json()["field"]["id"]
        bind_tenant(self.organization)
        entity_row = Entity.objects.get(pk=entity_id)
        definition = {
            "formatVersion": 1,
            "entityId": entity_id,
            "name": "Open requests",
            "kind": "grid",
            "columns": [
                {"fieldId": title_id, "label": "Title"},
                {"fieldId": amount_id, "label": "Amount"},
            ],
            "sort": [],
            "filter": None,
            "actions": ["create", "edit", "view"],
            "forms": {"create": None, "edit": None, "view": None},
        }
        if filter_amount:
            definition["filter"] = {
                "op": "eq",
                "left": {"fieldId": amount_id},
                "right": {"type": "text", "value": "10"},
            }
        view = create_view(
            organization=self.organization,
            entity=entity_row,
            name="Open requests",
            alias="open-requests",
            definition=definition,
        )
        if hide_amount:
            employee_role = Role.objects.get(organization=self.organization, key="employee")
            FieldPermission.objects.filter(
                organization=self.organization,
                role=employee_role,
                field_id=amount_id,
            ).update(access=FieldPermission.Access.HIDDEN)
        navigation = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Open requests",
                "targetViewId": str(view.id),
            },
            format="json",
        )
        self.assertEqual(navigation.status_code, 201, navigation.content)
        self.draft_revision = navigation.json()["draftRevision"]
        published = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        self.draft_revision = published.json()["application"]["draftRevision"]
        self.view = view
        self.title_id = title_id
        self.amount_id = amount_id
        self.entity_id = entity_id
        return str(view.id)

    def test_runtime_view_uses_published_snapshot_and_omits_hidden_columns(self) -> None:
        view_id = self._publish_view(hide_amount=True)
        runtime = self.employee_client.get(self._runtime_url(view_id))
        self.assertEqual(runtime.status_code, 200, runtime.content)
        payload = runtime.json()
        self.assertEqual(payload["name"], "Open requests")
        self.assertEqual(payload["actions"], ["create", "edit", "view"])
        self.assertEqual([column["fieldId"] for column in payload["columns"]], [self.title_id])
        self.assertNotIn(self.amount_id, str(payload["columns"]))
        schema = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/schema"
        )
        self.assertEqual(schema.status_code, 200, schema.content)
        self.assertEqual(
            [item["id"] for item in schema.json()["fields"]],
            [self.title_id],
        )
        self.assertNotIn(self.amount_id, schema.content.decode())
        bind_tenant(self.organization)
        self.view.refresh_from_db()
        replace_view_draft(
            organization=self.organization,
            view_id=self.view.id,
            definition={
                **self.view.draft_definition,
                "name": "Draft rename",
                "columns": [{"fieldId": self.title_id, "label": "Renamed"}],
            },
            expected_draft_revision=self.view.draft_revision,
        )
        frozen = self.employee_client.get(self._runtime_url(view_id))
        self.assertEqual(frozen.status_code, 200, frozen.content)
        self.assertEqual(frozen.json()["name"], "Open requests")
        self.assertEqual(frozen.json()["columns"][0]["label"], "Title")

        unpublished = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/unpublish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(unpublished.status_code, 200, unpublished.content)
        missing = self.employee_client.get(self._runtime_url(view_id))
        self.assertEqual(missing.status_code, 404, missing.content)

    def test_runtime_view_hides_unreadable_filters_and_denies_builders(self) -> None:
        view_id = self._publish_view(hide_amount=True, filter_amount=True)
        hidden_filter = self.employee_client.get(self._runtime_url(view_id))
        self.assertEqual(hidden_filter.status_code, 403, hidden_filter.content)
        self.assertNotIn(self.amount_id, hidden_filter.content.decode())
        builder = self.builder_client.get(self._runtime_url(view_id))
        self.assertEqual(builder.status_code, 403, builder.content)
        owner = self.owner_client.get(self._runtime_url(view_id))
        self.assertEqual(owner.status_code, 403, owner.content)
        foreign = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/views/{view_id}/runtime"
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().get(self._runtime_url(view_id))
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

    def test_runtime_view_drops_archived_columns_and_rejects_stale_filters(self) -> None:
        view_id = self._publish_view()
        bind_tenant(self.organization)
        amount = EntityField.objects.get(pk=self.amount_id)
        amount.status = EntityField.Status.ARCHIVED
        amount.save(update_fields=["status", "updated_at"])
        runtime = self.employee_client.get(self._runtime_url(view_id))
        self.assertEqual(runtime.status_code, 200, runtime.content)
        self.assertEqual(
            [column["fieldId"] for column in runtime.json()["columns"]],
            [self.title_id],
        )
        self.assertNotIn(self.amount_id, runtime.content.decode())

    def test_runtime_view_rejects_stale_archived_filters(self) -> None:
        filtered_id = self._publish_view(filter_amount=True)
        bind_tenant(self.organization)
        amount = EntityField.objects.get(pk=self.amount_id)
        amount.status = EntityField.Status.ARCHIVED
        amount.save(update_fields=["status", "updated_at"])
        stale = self.employee_client.get(self._runtime_url(filtered_id))
        self.assertEqual(stale.status_code, 400, stale.content)
        self.assertNotIn(self.amount_id, stale.content.decode())

    def test_runtime_view_and_schema_report_export_only_with_grant(self) -> None:
        view_id = self._publish_view()
        runtime = self.employee_client.get(self._runtime_url(view_id))
        self.assertEqual(runtime.status_code, 200, runtime.content)
        self.assertNotIn("export", runtime.json()["actions"])
        schema = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/schema"
        )
        self.assertEqual(schema.status_code, 200, schema.content)
        self.assertFalse(schema.json()["canExport"])
        bind_tenant(self.organization)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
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
        granted = self.employee_client.get(self._runtime_url(view_id))
        self.assertEqual(granted.status_code, 200, granted.content)
        self.assertIn("export", granted.json()["actions"])
        granted_schema = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/schema"
        )
        self.assertEqual(granted_schema.status_code, 200, granted_schema.content)
        self.assertTrue(granted_schema.json()["canExport"])
        builder_schema = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/schema"
        )
        self.assertEqual(builder_schema.status_code, 200, builder_schema.content)
        self.assertFalse(builder_schema.json()["canExport"])
        owner = self.owner_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/entities/"
                f"{self.entity_id}/records/export"
            ),
            {"mode": "all"},
            format="json",
        )
        self.assertEqual(owner.status_code, 403, owner.content)
