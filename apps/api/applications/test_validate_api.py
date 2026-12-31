from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, NavigationItem
from entities.models import Entity, EntityField
from identity.models import User
from policy.models import FieldPermission
from tenancy.models import Membership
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


class ApplicationValidateApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("validate-api-owner@example.com", self.password)
        self.builder = _activate_user("validate-api-builder@example.com", self.password)
        self.employee = _activate_user("validate-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Validate API Org",
            slug="validate-api-org",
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
        self.other_owner = _activate_user("validate-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Validate API Other",
            slug="validate-api-other",
        )

    def _validate_url(self, application_id: str | None = None, organization_id=None) -> str:
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/applications/"
            f"{application_id or self.application_id}/validate"
        )

    def _attach_entity(self) -> dict:
        created = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["entity"]

    def _add_field(self, entity_id: str, label: str, field_type: str = "text") -> dict:
        created = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": label,
                "fieldType": field_type,
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["field"]

    def test_blank_and_configured_drafts_validate_without_publishing(self) -> None:
        blank = self.builder_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(blank.status_code, 200, blank.content)
        self.assertTrue(blank.json()["valid"])
        self.assertEqual(blank.json()["issues"], [])
        entity = self._attach_entity()
        self._add_field(entity["id"], "Title")
        valid = self.builder_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(valid.status_code, 200, valid.content)
        self.assertTrue(valid.json()["valid"], valid.content)
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertIsNone(application.active_version_id)
        self.assertEqual(application.draft_revision, self.draft_revision)

    def test_invalid_rules_views_and_permissions_are_reported(self) -> None:
        entity = self._attach_entity()
        title = self._add_field(entity["id"], "Title")
        amount = self._add_field(entity["id"], "Amount")
        bind_tenant(self.organization)
        EntityField.objects.filter(pk=title["id"]).update(
            validation=[
                {
                    "kind": "visibleWhen",
                    "condition": {
                        "formatVersion": 1,
                        "expression": {
                            "op": "eq",
                            "left": {"fieldId": amount["id"]},
                            "right": {"type": "text", "value": "show"},
                        },
                    },
                }
            ]
        )
        EntityField.objects.filter(pk=amount["id"]).update(
            validation=[
                {
                    "kind": "visibleWhen",
                    "condition": {
                        "formatVersion": 1,
                        "expression": {
                            "op": "eq",
                            "left": {"fieldId": title["id"]},
                            "right": {"type": "text", "value": "show"},
                        },
                    },
                }
            ]
        )
        FieldPermission.objects.filter(field_id=title["id"]).delete()
        nav = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Requests",
                "targetEntityId": entity["id"],
                "targetViewId": str(uuid4()),
            },
            format="json",
        )
        self.assertEqual(nav.status_code, 201, nav.content)
        self.draft_revision = nav.json()["draftRevision"]
        invalid = self.builder_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(invalid.status_code, 200, invalid.content)
        payload = invalid.json()
        self.assertFalse(payload["valid"])
        codes = {issue["code"] for issue in payload["issues"]}
        self.assertIn("RECURSIVE_RULES", codes)
        self.assertIn("MISSING_FIELD_PERMISSION", codes)
        self.assertIn("NAVIGATION_VIEW_MISSING", codes)
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertIsNone(application.active_version_id)

    def test_choice_fields_without_options_and_archived_navigation_fail(self) -> None:
        entity = self._attach_entity()
        self._add_field(entity["id"], "Priority", "dropdown")
        missing_options = self.builder_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(missing_options.status_code, 200, missing_options.content)
        self.assertIn(
            "CHOICE_OPTIONS_REQUIRED",
            {issue["code"] for issue in missing_options.json()["issues"]},
        )
        nav = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Requests",
                "targetEntityId": entity["id"],
            },
            format="json",
        )
        self.assertEqual(nav.status_code, 201, nav.content)
        self.draft_revision = nav.json()["draftRevision"]
        bind_tenant(self.organization)
        Entity.objects.filter(pk=entity["id"]).update(status=Entity.Status.ARCHIVED)
        invalid = self.builder_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(invalid.status_code, 200, invalid.content)
        codes = {issue["code"] for issue in invalid.json()["issues"]}
        self.assertIn("NAVIGATION_ENTITY_MISSING", codes)
        self.assertFalse(invalid.json()["valid"])

    def test_validate_requires_configure_and_hides_foreign_applications(self) -> None:
        employee = self.employee_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(owner.status_code, 403, owner.content)
        missing = self.builder_client.post(
            self._validate_url(application_id=str(uuid4())),
            {},
            format="json",
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.post(
            self._validate_url(organization_id=self.other_org.id),
            {},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        bind_tenant(self.organization)
        self.assertEqual(
            NavigationItem.objects.filter(application_id=self.application_id).count(),
            0,
        )

    def test_validate_requires_auth_and_csrf(self) -> None:
        anonymous = APIClient().post(self._validate_url(), {}, format="json")
        self.assertEqual(anonymous.status_code, 401, anonymous.content)
        self.assertEqual(anonymous.json()["error"]["code"], "AUTH_REQUIRED")
        bare = _csrf_client()
        _login(bare, self.builder.email, self.password)
        bare.credentials()
        csrf_denied = bare.post(self._validate_url(), {}, format="json")
        self.assertEqual(csrf_denied.status_code, 403, csrf_denied.content)

    def test_archived_lookup_target_is_reported(self) -> None:
        vendor = self._attach_entity()
        created = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Orders"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        orders = created.json()["entity"]
        lookup = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{orders['id']}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Vendor",
                "fieldType": "lookup",
                "configuration": {"targetEntityId": vendor["id"]},
            },
            format="json",
        )
        self.assertEqual(lookup.status_code, 201, lookup.content)
        self.draft_revision = lookup.json()["draftRevision"]
        archived = self.builder_client.delete(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{vendor['id']}"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        invalid = self.builder_client.post(self._validate_url(), {}, format="json")
        self.assertEqual(invalid.status_code, 200, invalid.content)
        self.assertFalse(invalid.json()["valid"])
        self.assertIn(
            "INVALID_FIELD",
            {issue["code"] for issue in invalid.json()["issues"]},
        )
