from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditEvent
from identity.models import User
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


class FormApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("form-api-owner@example.com", self.password)
        self.builder = _activate_user("form-api-builder@example.com", self.password)
        self.employee = _activate_user("form-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Form API Org",
            slug="form-api-org",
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
            f"/api/v1/organizations/{self.organization.id}/members/{self.builder_membership.id}/roles",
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
        attached = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 1, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(attached.status_code, 201, attached.content)
        self.entity_id = attached.json()["entity"]["id"]
        self.draft_revision = attached.json()["draftRevision"]
        field = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Title",
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(field.status_code, 201, field.content)
        self.field_id = field.json()["field"]["id"]
        self.draft_revision = field.json()["draftRevision"]
        self.other_owner = _activate_user("form-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Form API Other",
            slug="form-api-other",
        )

    def _entities_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities{suffix}"
        )

    def _fields_url(self, suffix: str = "") -> str:
        return self._entities_url(f"/{self.entity_id}/fields{suffix}")

    def _forms_url(self, suffix: str = "") -> str:
        return self._entities_url(f"/{self.entity_id}/forms{suffix}")

    def _layout(self, form_id: str, *, field_id: str | None = None) -> dict:
        placed = field_id or self.field_id
        return {
            "formatVersion": 1,
            "formId": form_id,
            "entityId": self.entity_id,
            "name": "Request form",
            "modes": ["create", "edit", "view"],
            "layout": [
                {
                    "id": str(uuid4()),
                    "kind": "section",
                    "label": "Request",
                    "children": [
                        {
                            "id": str(uuid4()),
                            "kind": "columns",
                            "count": 2,
                            "children": [
                                {
                                    "id": str(uuid4()),
                                    "kind": "field",
                                    "fieldId": placed,
                                    "span": 6,
                                },
                                {
                                    "id": str(uuid4()),
                                    "kind": "group",
                                    "label": "Details",
                                    "children": [],
                                },
                            ],
                        }
                    ],
                }
            ],
        }

    def test_builder_creates_and_updates_form_layout(self) -> None:
        listed = self.builder_client.get(self._forms_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(listed.json()["forms"], [])

        created = self.builder_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Request form"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        form = created.json()["form"]
        self.assertEqual(form["alias"], "request-form")
        self.assertEqual(form["draftRevision"], 1)
        self.assertEqual(form["draftDefinition"]["layout"], [])
        self.assertEqual(created.json()["draftRevision"], self.draft_revision + 1)
        self.draft_revision = created.json()["draftRevision"]

        detail = self.builder_client.get(self._forms_url(f"/{form['id']}"))
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.json()["form"]["id"], form["id"])

        saved = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": form["draftRevision"],
                "definition": self._layout(form["id"]),
            },
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        layout = saved.json()["form"]["draftDefinition"]["layout"]
        self.assertEqual(layout[0]["kind"], "section")
        self.assertEqual(layout[0]["children"][0]["kind"], "columns")
        self.assertEqual(layout[0]["children"][0]["count"], 2)
        self.assertEqual(saved.json()["form"]["draftRevision"], 2)
        self.assertEqual(saved.json()["draftRevision"], self.draft_revision + 1)
        self.draft_revision = saved.json()["draftRevision"]

        duplicate = self.builder_client.post(
            self._forms_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "name": "Request form",
                "alias": "request-form",
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")

        stale = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": 1,
                "definition": self._layout(form["id"]),
            },
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")

        unknown_field = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": 2,
                "definition": self._layout(form["id"], field_id=str(uuid4())),
            },
            format="json",
        )
        self.assertEqual(unknown_field.status_code, 400, unknown_field.content)
        self.assertEqual(unknown_field.json()["error"]["code"], "VALIDATION_FAILED")

        invalid = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": 2,
                "definition": {"formatVersion": 1, "layout": []},
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, 400, invalid.content)

        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.entity.form.create",
                target_id=form["id"],
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.entity.form.draft.update",
                target_id=form["id"],
            ).exists()
        )

    def test_form_routes_deny_unauthorized_and_foreign_access(self) -> None:
        created = self.builder_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Request form"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        form_id = created.json()["form"]["id"]
        self.draft_revision = created.json()["draftRevision"]

        owner_denied = self.owner_client.get(self._forms_url())
        self.assertEqual(owner_denied.status_code, 403)
        employee_denied = self.employee_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Nope"},
            format="json",
        )
        self.assertEqual(employee_denied.status_code, 403)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/forms"
        )
        self.assertEqual(foreign.status_code, 404)
        missing = self.builder_client.get(self._forms_url(f"/{uuid4()}"))
        self.assertEqual(missing.status_code, 404)
        anonymous = APIClient()
        unsigned = anonymous.get(self._forms_url())
        self.assertEqual(unsigned.status_code, 401)

        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200, closed.content)
        listed = self.builder_client.get(self._forms_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        denied = self.builder_client.patch(
            self._forms_url(f"/{form_id}"),
            {
                "expectedDraftRevision": 1,
                "definition": self._layout(form_id),
            },
            format="json",
        )
        self.assertEqual(denied.status_code, 403, denied.content)
