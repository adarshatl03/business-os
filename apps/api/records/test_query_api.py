from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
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


class RecordQueryApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("query-api-owner@example.com", self.password)
        self.builder = _activate_user("query-api-builder@example.com", self.password)
        self.employee = _activate_user("query-api-employee@example.com", self.password)
        self.peer = _activate_user("query-api-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Query API Org",
            slug="query-api-org",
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
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:query-api-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.own = self._record(
            self.employee,
            {str(self.title.id): "Paper", str(self.salary.id): "hidden-own"},
        )
        self.peer_record = self._record(
            self.peer,
            {str(self.title.id): "Paper", str(self.salary.id): "hidden-peer"},
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        self.other_owner = _activate_user("query-api-tenant-b@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Query API Other",
            slug="query-api-other",
        )
        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_application = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        other_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_application,
            name="Request",
            alias="request",
        )
        other_title = EntityField.objects.create(
            organization=self.other_org,
            entity=other_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.other_org, field=other_title)
        other_schema = EntityVersion.objects.create(
            organization=self.other_org,
            entity=other_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:query-api-b",
            published_by=self.other_owner,
            published_at=timezone.now(),
        )
        self.other_entity = other_entity
        EntityRecord.objects.create(
            organization=self.other_org,
            entity=other_entity,
            schema_version=other_schema,
            data={str(other_title.id): "Paper"},
            created_by=self.other_owner,
            updated_by=self.other_owner,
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

    def _query_url(self, entity_id=None, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records/query"
        )

    def test_query_search_filter_and_count_stay_inside_tenant_and_scope(self) -> None:
        queried = self.employee_client.post(
            self._query_url(),
            {
                "search": "Paper",
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": str(self.title.id)},
                    "right": {"type": "text", "value": "Paper"},
                },
            },
            format="json",
        )
        self.assertEqual(queried.status_code, 200, queried.content)
        payload = queried.json()
        self.assertEqual(payload["total"], 1)
        self.assertEqual([item["id"] for item in payload["items"]], [str(self.own.id)])
        self.assertNotIn(str(self.salary.id), payload["items"][0]["data"])
        self.assertEqual(payload["items"][0]["data"][str(self.title.id)], "Paper")
        self.assertNotIn("lookups", payload["items"][0])
        foreign = self.employee_client.post(
            self._query_url(entity_id=self.other_entity.id, organization_id=self.other_org.id),
            {"search": "Paper"},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        guessed = self.employee_client.post(
            self._query_url(entity_id=uuid4()),
            {"search": "Paper"},
            format="json",
        )
        self.assertEqual(guessed.status_code, 404, guessed.content)

    def test_hidden_filter_sort_select_and_malformed_queries_fail_safely(self) -> None:
        hidden = self.employee_client.post(
            self._query_url(),
            {
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": str(self.salary.id)},
                    "right": {"type": "text", "value": "hidden-own"},
                }
            },
            format="json",
        )
        self.assertEqual(hidden.status_code, 400, hidden.content)
        self.assertEqual(hidden.json()["error"]["code"], "VALIDATION_FAILED")
        self.assertNotIn(str(self.salary.id), hidden.content.decode())
        sorted_hidden = self.employee_client.post(
            self._query_url(),
            {"sort": [{"fieldId": str(self.salary.id), "direction": "asc"}]},
            format="json",
        )
        self.assertEqual(sorted_hidden.status_code, 400, sorted_hidden.content)
        self.assertNotIn(str(self.salary.id), sorted_hidden.content.decode())
        selected_hidden = self.employee_client.post(
            self._query_url(),
            {"select": [str(self.salary.id)]},
            format="json",
        )
        self.assertEqual(selected_hidden.status_code, 400, selected_hidden.content)
        self.assertNotIn(str(self.salary.id), selected_hidden.content.decode())
        unknown = self.employee_client.post(
            self._query_url(),
            {"sql": "select 1"},
            format="json",
        )
        self.assertEqual(unknown.status_code, 400, unknown.content)
        oversized = self.employee_client.post(
            self._query_url(),
            {"pageSize": 101},
            format="json",
        )
        self.assertEqual(oversized.status_code, 400, oversized.content)

    def test_hidden_searchable_values_do_not_match_http_search(self) -> None:
        searched = self.employee_client.post(
            self._query_url(),
            {"search": "hidden-own"},
            format="json",
        )
        self.assertEqual(searched.status_code, 200, searched.content)
        self.assertEqual(searched.json()["total"], 0)
        self.assertEqual(searched.json()["items"], [])

    def test_lookup_search_omits_hidden_labels_and_out_of_scope_records(self) -> None:
        record_lookups = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/lookups",
            {"search": "hidden-own"},
        )
        self.assertEqual(record_lookups.status_code, 200, record_lookups.content)
        self.assertEqual(record_lookups.json()["items"], [])
        visible = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/lookups",
            {"search": "Paper"},
        )
        self.assertEqual(visible.status_code, 200, visible.content)
        self.assertEqual([item["id"] for item in visible.json()["items"]], [str(self.own.id)])
        self.assertEqual(visible.json()["items"][0]["label"], "Paper")
        users = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/lookups/users",
            {"search": "query-api-employee"},
        )
        self.assertEqual(users.status_code, 200, users.content)
        self.assertEqual([item["label"] for item in users.json()["items"]], [self.employee.email])
        foreign_users = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/lookups/users",
        )
        self.assertEqual(foreign_users.status_code, 404, foreign_users.content)

    def test_lookup_search_http_pages_with_a_cursor_and_rejects_tampering(self) -> None:
        bind_tenant(self.organization)
        extra = self._record(
            self.employee,
            {str(self.title.id): "Ink", str(self.salary.id): "hidden-own-2"},
        )
        first = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/lookups",
            {"pageSize": "1"},
        )
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(len(first.json()["items"]), 1)
        self.assertTrue(first.json()["hasMore"])
        self.assertIsNotNone(first.json()["nextCursor"])
        second = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/lookups",
            {"pageSize": "1", "cursor": first.json()["nextCursor"]},
        )
        self.assertEqual(second.status_code, 200, second.content)
        self.assertEqual(len(second.json()["items"]), 1)
        self.assertNotEqual(second.json()["items"][0]["id"], first.json()["items"][0]["id"])
        self.assertIn(
            {first.json()["items"][0]["id"], second.json()["items"][0]["id"]},
            [{str(self.own.id), str(extra.id)}],
        )
        users = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/lookups/users",
            {"pageSize": "1"},
        )
        self.assertEqual(users.status_code, 200, users.content)
        self.assertEqual(len(users.json()["items"]), 1)
        self.assertTrue(users.json()["hasMore"])
        next_users = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/lookups/users",
            {"pageSize": "1", "cursor": users.json()["nextCursor"]},
        )
        self.assertEqual(next_users.status_code, 200, next_users.content)
        self.assertNotEqual(next_users.json()["items"][0]["id"], users.json()["items"][0]["id"])
        tampered = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/lookups/users",
            {"pageSize": "1", "cursor": "not-a-cursor"},
        )
        self.assertEqual(tampered.status_code, 400, tampered.content)
        self.assertEqual(tampered.json()["error"]["code"], "VALIDATION_FAILED")

    def test_query_requires_auth_csrf_and_record_read(self) -> None:
        owner_denied = self.owner_client.post(self._query_url(), {}, format="json")
        self.assertEqual(owner_denied.status_code, 403, owner_denied.content)
        builder_denied = self.builder_client.post(self._query_url(), {}, format="json")
        self.assertEqual(builder_denied.status_code, 403, builder_denied.content)
        csrf_headers = dict(self.employee_client._credentials)
        self.employee_client.credentials()
        no_csrf = self.employee_client.post(self._query_url(), {}, format="json")
        self.employee_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403, no_csrf.content)
        anon = APIClient()
        unauthenticated = anon.post(self._query_url(), {}, format="json")
        self.assertEqual(unauthenticated.status_code, 401, unauthenticated.content)

    def test_query_http_pages_without_skip_or_repeat_and_omits_hidden_fields(self) -> None:
        second = self._record(
            self.employee,
            {str(self.title.id): "Ink", str(self.salary.id): "hidden-own-2"},
        )
        third = self._record(
            self.employee,
            {str(self.title.id): "Staples", str(self.salary.id): "hidden-own-3"},
        )
        first = self.employee_client.post(
            self._query_url(),
            {"pageSize": 1, "sort": [{"fieldId": str(self.title.id), "direction": "asc"}]},
            format="json",
        )
        self.assertEqual(first.status_code, 200, first.content)
        self.assertTrue(first.json()["hasMore"])
        self.assertIsNotNone(first.json()["nextCursor"])
        self.assertEqual(first.json()["total"], 3)
        self.assertNotIn(str(self.salary.id), first.content.decode())
        self.assertNotIn("hidden-own", first.content.decode())
        seen = [first.json()["items"][0]["id"]]
        cursor = first.json()["nextCursor"]
        while cursor:
            page = self.employee_client.post(
                self._query_url(),
                {
                    "pageSize": 1,
                    "cursor": cursor,
                    "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
                },
                format="json",
            )
            self.assertEqual(page.status_code, 200, page.content)
            self.assertNotIn(str(self.salary.id), page.content.decode())
            seen.extend(item["id"] for item in page.json()["items"])
            cursor = page.json()["nextCursor"]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(set(seen), {str(self.own.id), str(second.id), str(third.id)})
        tampered = self.employee_client.post(
            self._query_url(),
            {"pageSize": 1, "cursor": "not-a-cursor"},
            format="json",
        )
        self.assertEqual(tampered.status_code, 400, tampered.content)
        self.assertNotIn(str(self.salary.id), tampered.content.decode())

    @override_settings(QUERY_RATE_LIMIT=1, QUERY_RATE_WINDOW_SECONDS=60)
    def test_query_rate_limit_returns_safe_429(self) -> None:
        first = self.employee_client.post(self._query_url(), {}, format="json")
        self.assertEqual(first.status_code, 200, first.content)
        second = self.employee_client.post(self._query_url(), {}, format="json")
        self.assertEqual(second.status_code, 429, second.content)
        self.assertEqual(second.json()["error"]["code"], "RATE_LIMITED")
        self.assertNotIn("sql", second.content.decode().lower())
