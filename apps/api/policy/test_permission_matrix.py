from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from identity.totp import totp_code
from policy.actions import PROTECTED_ACTIONS
from policy.authorization import authorize, authorize_support
from policy.models import Role, RoleAssignment
from policy.resolution import AuthorizationTarget
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

SEEDED_ROLES = ("owner", "builder", "manager", "employee", "auditor")
ROLE_ALLOWS = {
    "owner": {
        "organization.settings.update",
        "organization.members.manage",
        "organization.roles.manage",
        "organization.export",
        "organization.close",
        "support.grant.approve",
    },
    "builder": {"application.configure", "application.publish"},
    "manager": {"record.read", "workflow.approve"},
    "employee": {"record.create", "record.read", "record.update"},
    "auditor": {"record.read", "audit.read"},
}


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _activate_user(email: str, password: str, *, staff: bool = False) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.is_staff = staff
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


def _enroll_mfa(client: APIClient) -> str:
    enrolled = client.post("/api/v1/auth/mfa/enroll", format="json")
    if enrolled.status_code != 200:
        raise AssertionError(enrolled.content)
    secret = enrolled.json()["secret"]
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
    confirmed = client.post(
        "/api/v1/auth/mfa/confirm",
        {"code": totp_code(secret)},
        format="json",
    )
    if confirmed.status_code != 200:
        raise AssertionError(confirmed.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
    return secret


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class PermissionMatrixTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("matrix-owner@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Matrix Org",
            slug="matrix-org",
        )
        bind_tenant(self.organization)
        self.owner_membership = Membership.objects.get(
            organization=self.organization,
            user=self.owner,
        )
        self.role_users: dict[str, User] = {"owner": self.owner}
        self.role_memberships: dict[str, Membership] = {"owner": self.owner_membership}
        self.clients: dict[str, APIClient] = {}
        owner_client = _csrf_client()
        _login(owner_client, self.owner.email, self.password)
        self.clients["owner"] = owner_client

        for role_key in ("builder", "manager", "employee", "auditor"):
            user = _activate_user(f"matrix-{role_key}@example.com", self.password)
            bind_tenant(self.organization)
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
            bind_tenant(self.organization)
            if role_key != "employee":
                RoleAssignment.objects.filter(membership=membership).delete()
                RoleAssignment.objects.create(
                    organization=self.organization,
                    membership=membership,
                    role=Role.objects.get(organization=self.organization, key=role_key),
                )
            client = _csrf_client()
            _login(client, user.email, self.password)
            self.role_users[role_key] = user
            self.role_memberships[role_key] = membership
            self.clients[role_key] = client

        self.other_owner = _activate_user("matrix-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Matrix Other",
            slug="matrix-other",
        )
        self.stranger = _activate_user("matrix-stranger@example.com", self.password)
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        self.stranger_client = stranger_client

        self.operator = _activate_user("matrix-operator@example.com", self.password, staff=True)
        operator_client = _csrf_client()
        _login(operator_client, self.operator.email, self.password)
        self.operator_secret = _enroll_mfa(operator_client)
        self.operator_client = operator_client
        self.anon = APIClient()

    def _request(self, client: APIClient, method: str, path: str, data: dict | None = None):
        caller = getattr(client, method)
        if method == "get":
            return caller(path)
        return caller(path, data or {}, format="json")

    def test_authorize_matches_seeded_role_families(self) -> None:
        bind_tenant(self.organization)
        target = AuthorizationTarget(organization_id=self.organization.id)
        for role_key, membership in self.role_memberships.items():
            membership = Membership.objects.select_related("organization").get(pk=membership.pk)
            allowed = ROLE_ALLOWS[role_key]
            for action in sorted(PROTECTED_ACTIONS):
                decision = authorize(membership=membership, action=action, target=target)
                self.assertEqual(decision.allowed, action in allowed, f"{role_key}:{action}")

        operator_denied = authorize_support(
            actor=self.operator,
            action="support.records.read",
            organization_id=self.organization.id,
        )
        self.assertFalse(operator_denied.allowed)

    def test_http_matrix_covers_current_surfaces_and_seeded_roles(self) -> None:
        org = self.organization.id
        member_id = self.role_memberships["employee"].id
        grant_id = uuid4()
        invitation_id = uuid4()
        read_paths = (
            ("get", f"/api/v1/organizations/{org}", None),
            ("get", f"/api/v1/organizations/{org}/members", None),
            ("post", f"/api/v1/organizations/{org}/switch", None),
        )
        owner_paths = (
            ("patch", f"/api/v1/organizations/{org}", {"name": "Matrix Org Updated"}),
            ("get", f"/api/v1/organizations/{org}/invitations", None),
            (
                "post",
                f"/api/v1/organizations/{org}/invitations",
                {"email": "matrix-invitee@example.com", "role": "member"},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/invitations/{invitation_id}/revoke",
                None,
            ),
            (
                "patch",
                f"/api/v1/organizations/{org}/members/{member_id}",
                {"role": "member"},
            ),
            ("delete", f"/api/v1/organizations/{org}/members/{uuid4()}", None),
            ("post", f"/api/v1/organizations/{org}/transfer-owner", {}),
            ("post", f"/api/v1/organizations/{org}/close", {}),
            ("post", f"/api/v1/organizations/{org}/export", {}),
            ("get", f"/api/v1/organizations/{org}/roles", None),
            (
                "get",
                f"/api/v1/organizations/{org}/members/{member_id}/roles",
                None,
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/members/{member_id}/roles",
                {"roleKey": "builder"},
            ),
            (
                "delete",
                f"/api/v1/organizations/{org}/members/{member_id}/roles/builder",
                None,
            ),
            ("get", f"/api/v1/organizations/{org}/support-grants", None),
            (
                "post",
                f"/api/v1/organizations/{org}/support-grants/{grant_id}/approve",
                {},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/support-grants/{grant_id}/revoke",
                {},
            ),
        )
        audit_path = ("get", f"/api/v1/organizations/{org}/audit-events", None)
        record_read_paths = (
            (
                "post",
                f"/api/v1/organizations/{org}/entities/{uuid4()}/records/query",
                {},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/entities/{uuid4()}/lookups",
                None,
            ),
            ("get", f"/api/v1/organizations/{org}/lookups/users", None),
        )
        schema_read_paths = (
            (
                "get",
                f"/api/v1/organizations/{org}/entities/{uuid4()}/schema",
                None,
            ),
        )
        record_export_path = (
            "post",
            f"/api/v1/organizations/{org}/entities/{uuid4()}/records/export",
            {"mode": "all"},
        )
        application_paths = (
            ("get", f"/api/v1/organizations/{org}/applications", None),
            ("post", f"/api/v1/organizations/{org}/applications", {"name": "Matrix App"}),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}",
                None,
            ),
            (
                "patch",
                f"/api/v1/organizations/{org}/applications/{uuid4()}",
                {"expectedDraftRevision": 1, "name": "Matrix App"},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/navigation",
                None,
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/navigation",
                {"expectedDraftRevision": 1, "label": "Matrix menu"},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/navigation/reorder",
                {"expectedDraftRevision": 1, "itemIds": []},
            ),
            (
                "patch",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/navigation/{uuid4()}",
                {"expectedDraftRevision": 1, "label": "Matrix menu"},
            ),
            (
                "delete",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/navigation/{uuid4()}",
                {"expectedDraftRevision": 1},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities",
                None,
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities",
                {"expectedDraftRevision": 1, "name": "Matrix entity"},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}",
                None,
            ),
            (
                "patch",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}",
                {"expectedDraftRevision": 1, "name": "Matrix entity"},
            ),
            (
                "delete",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}",
                {"expectedDraftRevision": 1},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/dependencies",
                None,
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/preview",
                None,
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/validate",
                {},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/versions",
                None,
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/publish",
                {"expectedDraftRevision": 1},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/unpublish",
                {"expectedDraftRevision": 1},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/republish",
                {"expectedDraftRevision": 1},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/rollback",
                {"expectedDraftRevision": 1, "versionId": str(uuid4())},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/schema-changes",
                None,
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/migrations/history",
                None,
            ),
            (
                "get",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/"
                    f"migrations/history/{uuid4()}"
                ),
                None,
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/migrations/preview",
                {"expectedDraftRevision": 1},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/migrations/recovery",
                None,
            ),
            (
                "post",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/"
                    f"migrations/{uuid4()}/approve"
                ),
                {"expectedDraftRevision": 1},
            ),
            (
                "post",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/"
                    f"migrations/{uuid4()}/execute"
                ),
                {"expectedDraftRevision": 1},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/archive",
                {"expectedDraftRevision": 1},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/fields",
                None,
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/fields",
                {"expectedDraftRevision": 1, "label": "Matrix field", "fieldType": "text"},
            ),
            (
                "post",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/fields/reorder",
                {"expectedDraftRevision": 1, "fieldIds": []},
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/fields/{uuid4()}",
                None,
            ),
            (
                "get",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/fields/{uuid4()}/dependencies",
                None,
            ),
            (
                "patch",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/fields/{uuid4()}",
                {"expectedDraftRevision": 1, "label": "Matrix field"},
            ),
            (
                "delete",
                f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}/fields/{uuid4()}",
                {"expectedDraftRevision": 1},
            ),
            (
                "get",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}"
                    f"/fields/{uuid4()}/options"
                ),
                None,
            ),
            (
                "post",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}"
                    f"/fields/{uuid4()}/options"
                ),
                {"expectedDraftRevision": 1, "label": "Matrix option"},
            ),
            (
                "post",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}"
                    f"/fields/{uuid4()}/options/reorder"
                ),
                {"expectedDraftRevision": 1, "optionIds": []},
            ),
            (
                "patch",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}"
                    f"/fields/{uuid4()}/options/{uuid4()}"
                ),
                {"expectedDraftRevision": 1, "label": "Matrix option"},
            ),
            (
                "delete",
                (
                    f"/api/v1/organizations/{org}/applications/{uuid4()}/entities/{uuid4()}"
                    f"/fields/{uuid4()}/options/{uuid4()}"
                ),
                {"expectedDraftRevision": 1},
            ),
        )

        for role_key, client in self.clients.items():
            for method, path, data in read_paths:
                with self.subTest(role=role_key, path=path, method=method):
                    response = self._request(client, method, path, data)
                    self.assertEqual(response.status_code, 200, response.content)

            for method, path, data in application_paths:
                with self.subTest(role=role_key, path=path, method=method):
                    payload = data
                    if method == "post" and path.endswith("/applications"):
                        payload = {"name": f"Matrix App {role_key}"}
                    response = self._request(client, method, path, payload)
                    if role_key == "builder":
                        if method == "get" and path.endswith("/applications"):
                            self.assertEqual(response.status_code, 200, response.content)
                        elif method == "post" and path.endswith("/applications"):
                            self.assertEqual(response.status_code, 201, response.content)
                        else:
                            self.assertEqual(response.status_code, 404, response.content)
                    else:
                        self.assertEqual(response.status_code, 403, response.content)

            for method, path, data in owner_paths:
                with self.subTest(role=role_key, path=path, method=method):
                    payload = data
                    if path.endswith("/invitations") and method == "post":
                        payload = {
                            "email": f"matrix-invitee-{role_key}@example.com",
                            "role": "member",
                        }
                    response = self._request(client, method, path, payload)
                    if role_key == "owner":
                        self.assertNotIn(response.status_code, {401, 403, 404}, response.content)
                    else:
                        self.assertEqual(response.status_code, 403, response.content)

            with self.subTest(role=role_key, path=audit_path[1]):
                response = self._request(client, *audit_path)
                expected = 200 if role_key == "auditor" else 403
                self.assertEqual(response.status_code, expected, response.content)

            for method, path, data in record_read_paths:
                with self.subTest(role=role_key, path=path, method=method):
                    response = self._request(client, method, path, data)
                    if role_key in {"manager", "employee", "auditor"}:
                        expected = 200 if path.endswith("/lookups/users") else 404
                        self.assertEqual(response.status_code, expected, response.content)
                    else:
                        self.assertEqual(response.status_code, 403, response.content)

            for method, path, data in schema_read_paths:
                with self.subTest(role=role_key, path=path, method=method):
                    response = self._request(client, method, path, data)
                    if role_key in {"builder", "manager", "employee", "auditor"}:
                        self.assertEqual(response.status_code, 404, response.content)
                    else:
                        self.assertEqual(response.status_code, 403, response.content)

            with self.subTest(role=role_key, path=record_export_path[1]):
                response = self._request(client, *record_export_path)
                self.assertEqual(response.status_code, 403, response.content)

            for method, path, data in (
                ("get", f"/api/v1/organizations/{org}/exports/{uuid4()}", None),
                ("get", f"/api/v1/organizations/{org}/exports/{uuid4()}/download", None),
            ):
                with self.subTest(role=role_key, path=path, method=method):
                    response = self._request(client, method, path, data)
                    self.assertEqual(response.status_code, 403, response.content)

            for path in (
                f"/api/v1/operator/organizations/{org}/suspend",
                f"/api/v1/operator/organizations/{org}/support-view",
            ):
                with self.subTest(role=role_key, path=path):
                    method = "get" if path.endswith("support-view") else "post"
                    response = self._request(client, method, path, {})
                    self.assertEqual(response.status_code, 403, response.content)

        for method, path, data in (
            *read_paths,
            *owner_paths,
            audit_path,
            *application_paths,
            *record_read_paths,
            *schema_read_paths,
            record_export_path,
            ("get", f"/api/v1/organizations/{org}/exports/{uuid4()}", None),
            ("get", f"/api/v1/organizations/{org}/exports/{uuid4()}/download", None),
        ):
            with self.subTest(actor="anon", path=path):
                response = self._request(self.anon, method, path, data)
                self.assertEqual(response.status_code, 401, response.content)
            with self.subTest(actor="stranger", path=path):
                response = self._request(self.stranger_client, method, path, data)
                self.assertEqual(response.status_code, 404, response.content)
            with self.subTest(actor="operator-as-tenant", path=path):
                response = self._request(self.operator_client, method, path, data)
                if "/support-grants/" in path and path.endswith("/revoke"):
                    self.assertEqual(response.status_code, 400, response.content)
                else:
                    self.assertEqual(response.status_code, 404, response.content)

        foreign = f"/api/v1/organizations/{self.other_org.id}"
        for role_key, client in self.clients.items():
            with self.subTest(role=role_key, path=foreign):
                response = client.get(foreign)
                self.assertEqual(response.status_code, 404, response.content)

        denied_support = self.operator_client.get(
            f"/api/v1/operator/organizations/{org}/support-view"
        )
        self.assertEqual(denied_support.status_code, 403)
        missing_support = self.operator_client.get(
            f"/api/v1/operator/organizations/{uuid4()}/support-view"
        )
        self.assertEqual(missing_support.status_code, 404)

        self.assertEqual(self.anon.get("/api/v1/health").status_code, 200)
        self.assertEqual(self.anon.get("/api/v1/ready").status_code, 200)
        self.assertEqual(self.clients["owner"].get("/api/v1/auth/me").status_code, 200)
        self.assertEqual(self.anon.get("/api/v1/auth/me").status_code, 401)

    def test_revoked_membership_loses_current_surfaces(self) -> None:
        bind_tenant(self.organization)
        membership = self.role_memberships["employee"]
        membership.status = Membership.Status.REVOKED
        membership.save(update_fields=["status", "updated_at"])
        client = self.clients["employee"]
        org = self.organization.id
        for path in (
            f"/api/v1/organizations/{org}",
            f"/api/v1/organizations/{org}/members",
            f"/api/v1/organizations/{org}/audit-events",
            f"/api/v1/organizations/{org}/applications",
            f"/api/v1/organizations/{org}/lookups/users",
        ):
            response = client.get(path)
            self.assertEqual(response.status_code, 404, response.content)
        denied = client.patch(
            f"/api/v1/organizations/{org}",
            {"name": "Nope"},
            format="json",
        )
        self.assertEqual(denied.status_code, 404)
