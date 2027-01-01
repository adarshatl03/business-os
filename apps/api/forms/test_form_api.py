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

        renamed_definition = saved.json()["form"]["draftDefinition"]
        renamed_definition["name"] = "Intake form"
        renamed_definition["modes"] = ["create", "edit"]
        renamed = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": saved.json()["form"]["draftRevision"],
                "definition": renamed_definition,
            },
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()["form"]["name"], "Intake form")
        self.assertEqual(renamed.json()["form"]["alias"], "request-form")
        self.assertEqual(renamed.json()["form"]["draftDefinition"]["modes"], ["create", "edit"])
        self.draft_revision = renamed.json()["draftRevision"]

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
                "expectedDraftRevision": renamed.json()["form"]["draftRevision"],
                "definition": self._layout(form["id"], field_id=str(uuid4())),
            },
            format="json",
        )
        self.assertEqual(unknown_field.status_code, 400, unknown_field.content)
        self.assertEqual(unknown_field.json()["error"]["code"], "VALIDATION_FAILED")

        invalid = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": renamed.json()["form"]["draftRevision"],
                "definition": {"formatVersion": 1, "layout": []},
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, 400, invalid.content)
        self.assertEqual(invalid.json()["error"]["code"], "VALIDATION_FAILED")

        unknown_kind = self._layout(form["id"])
        unknown_kind["layout"][0]["kind"] = "wizard"
        rejected_kind = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": renamed.json()["form"]["draftRevision"],
                "definition": unknown_kind,
            },
            format="json",
        )
        self.assertEqual(rejected_kind.status_code, 400, rejected_kind.content)
        self.assertEqual(rejected_kind.json()["error"]["code"], "VALIDATION_FAILED")

        unsupported_version = self._layout(form["id"])
        unsupported_version["formatVersion"] = 2
        rejected_version = self.builder_client.patch(
            self._forms_url(f"/{form['id']}"),
            {
                "expectedDraftRevision": renamed.json()["form"]["draftRevision"],
                "definition": unsupported_version,
            },
            format="json",
        )
        self.assertEqual(rejected_version.status_code, 400, rejected_version.content)
        self.assertEqual(rejected_version.json()["error"]["code"], "VALIDATION_FAILED")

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
        employee_patch = self.employee_client.patch(
            self._forms_url(f"/{form_id}"),
            {
                "expectedDraftRevision": 1,
                "definition": self._layout(form_id),
            },
            format="json",
        )
        self.assertEqual(employee_patch.status_code, 403)
        employee_draft_runtime = self.employee_client.get(
            self._forms_url(f"/{form_id}/runtime?mode=create")
        )
        self.assertEqual(employee_draft_runtime.status_code, 403)
        csrf_headers = dict(self.builder_client._credentials)
        self.builder_client.credentials()
        no_csrf = self.builder_client.patch(
            self._forms_url(f"/{form_id}"),
            {
                "expectedDraftRevision": 1,
                "definition": self._layout(form_id),
            },
            format="json",
        )
        self.builder_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403, no_csrf.content)
        invalid_mode = self.builder_client.get(self._forms_url(f"/{form_id}/runtime?mode=delete"))
        self.assertEqual(invalid_mode.status_code, 400, invalid_mode.content)
        self.assertEqual(invalid_mode.json()["error"]["code"], "VALIDATION_FAILED")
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

    def test_multiple_forms_and_action_selection(self) -> None:
        created = self.builder_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Request form"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        first_id = created.json()["form"]["id"]
        self.draft_revision = created.json()["draftRevision"]

        selection = self.builder_client.get(self._entities_url(f"/{self.entity_id}/form-selection"))
        self.assertEqual(selection.status_code, 200, selection.content)
        self.assertEqual(selection.json()["selection"]["actions"]["create"], first_id)
        self.assertEqual(selection.json()["selection"]["actions"]["edit"], first_id)
        self.assertEqual(selection.json()["selection"]["actions"]["view"], first_id)

        second = self.builder_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Approval form"},
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.content)
        second_id = second.json()["form"]["id"]
        self.draft_revision = second.json()["draftRevision"]
        listed = self.builder_client.get(self._forms_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(
            {form["id"] for form in listed.json()["forms"]},
            {first_id, second_id},
        )
        stayed = self.builder_client.get(self._entities_url(f"/{self.entity_id}/form-selection"))
        self.assertEqual(stayed.json()["selection"]["actions"]["create"], first_id)

        saved = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {
                    "formatVersion": 1,
                    "actions": {
                        "create": first_id,
                        "edit": second_id,
                        "view": second_id,
                    },
                    "views": [],
                },
            },
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(saved.json()["selection"]["actions"]["edit"], second_id)
        self.draft_revision = saved.json()["draftRevision"]

        selected = self.builder_client.get(
            self._entities_url(f"/{self.entity_id}/forms/runtime?mode=edit")
        )
        self.assertEqual(selected.status_code, 200, selected.content)
        self.assertEqual(selected.json()["formId"], second_id)
        self.assertEqual(selected.json()["source"], "draft")

        stale = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": 1,
                "selection": saved.json()["selection"],
            },
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")

        unknown = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {
                    "formatVersion": 1,
                    "actions": {"create": str(uuid4()), "edit": None, "view": None},
                    "views": [],
                },
            },
            format="json",
        )
        self.assertEqual(unknown.status_code, 400, unknown.content)
        self.assertEqual(unknown.json()["error"]["code"], "VALIDATION_FAILED")

        viewed = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {
                    "formatVersion": 1,
                    "actions": {
                        "create": first_id,
                        "edit": second_id,
                        "view": second_id,
                    },
                    "views": [{"viewId": str(uuid4()), "formId": first_id}],
                },
            },
            format="json",
        )
        self.assertEqual(viewed.status_code, 200, viewed.content)
        self.draft_revision = viewed.json()["draftRevision"]
        validated = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/validate",
            format="json",
        )
        self.assertEqual(validated.status_code, 200, validated.content)
        self.assertFalse(validated.json()["valid"])
        self.assertIn(
            "FORM_VIEW_MISSING",
            {issue["code"] for issue in validated.json()["issues"]},
        )

        owner_denied = self.owner_client.get(
            self._entities_url(f"/{self.entity_id}/form-selection")
        )
        self.assertEqual(owner_denied.status_code, 403)
        employee_denied = self.employee_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": viewed.json()["selection"],
            },
            format="json",
        )
        self.assertEqual(employee_denied.status_code, 403)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/form-selection"
        )
        self.assertEqual(foreign.status_code, 404)
        foreign_runtime = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/forms/runtime?mode=create"
        )
        self.assertEqual(foreign_runtime.status_code, 404)
        anonymous = APIClient().get(self._entities_url(f"/{self.entity_id}/form-selection"))
        self.assertEqual(anonymous.status_code, 401)
        csrf_headers = dict(self.builder_client._credentials)
        self.builder_client.credentials()
        no_csrf = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": viewed.json()["selection"],
            },
            format="json",
        )
        self.builder_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403, no_csrf.content)
        invalid_selection = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {"formatVersion": 2, "actions": {}, "views": []},
            },
            format="json",
        )
        self.assertEqual(invalid_selection.status_code, 400, invalid_selection.content)
        self.assertEqual(invalid_selection.json()["error"]["code"], "VALIDATION_FAILED")

        restored = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {
                    "formatVersion": 1,
                    "actions": {
                        "create": first_id,
                        "edit": second_id,
                        "view": second_id,
                    },
                    "views": [],
                },
            },
            format="json",
        )
        self.assertEqual(restored.status_code, 200, restored.content)
        self.draft_revision = restored.json()["draftRevision"]
        unbound = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {
                    "formatVersion": 1,
                    "actions": {"create": None, "edit": None, "view": None},
                    "views": [],
                },
            },
            format="json",
        )
        self.assertEqual(unbound.status_code, 200, unbound.content)
        self.draft_revision = unbound.json()["draftRevision"]
        missing = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/validate",
            format="json",
        )
        self.assertEqual(missing.status_code, 200, missing.content)
        self.assertFalse(missing.json()["valid"])
        self.assertIn(
            "FORM_SELECTION_REQUIRED",
            {issue["code"] for issue in missing.json()["issues"]},
        )
