from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import ApplicationVersion
from entities.models import Entity
from forms.models import Form
from identity.models import User
from policy.models import FieldPermission, Role
from records.models import EntityRecord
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


class FormRuntimeApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("form-runtime-owner@example.com", self.password)
        self.builder = _activate_user("form-runtime-builder@example.com", self.password)
        self.employee = _activate_user("form-runtime-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Form Runtime Org",
            slug="form-runtime-org",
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
        attached = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 1, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(attached.status_code, 201, attached.content)
        self.entity_id = attached.json()["entity"]["id"]
        self.draft_revision = attached.json()["draftRevision"]
        title = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Title",
                "fieldType": "text",
                "defaultValue": "Draft title",
            },
            format="json",
        )
        self.assertEqual(title.status_code, 201, title.content)
        self.title_id = title.json()["field"]["id"]
        self.draft_revision = title.json()["draftRevision"]
        salary = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Salary",
                "fieldType": "text",
                "defaultValue": "hidden-default",
            },
            format="json",
        )
        self.assertEqual(salary.status_code, 201, salary.content)
        self.salary_id = salary.json()["field"]["id"]
        self.draft_revision = salary.json()["draftRevision"]
        bind_tenant(self.organization)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.salary_id,
        ).update(access=FieldPermission.Access.HIDDEN)
        notes = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Notes",
                "fieldType": "text",
                "readOnly": True,
            },
            format="json",
        )
        self.assertEqual(notes.status_code, 201, notes.content)
        self.notes_id = notes.json()["field"]["id"]
        self.draft_revision = notes.json()["draftRevision"]
        form = self.builder_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Request form"},
            format="json",
        )
        self.assertEqual(form.status_code, 201, form.content)
        self.form_id = form.json()["form"]["id"]
        self.form_revision = form.json()["form"]["draftRevision"]
        self.draft_revision = form.json()["draftRevision"]
        saved = self.builder_client.patch(
            self._forms_url(f"/{self.form_id}"),
            {
                "expectedDraftRevision": self.form_revision,
                "definition": self._layout(self.form_id),
            },
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        self.form_revision = saved.json()["form"]["draftRevision"]
        self.draft_revision = saved.json()["draftRevision"]
        self.other_owner = _activate_user("form-runtime-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Form Runtime Other",
            slug="form-runtime-other",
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

    def _draft_runtime_url(self, mode: str) -> str:
        return self._forms_url(f"/{self.form_id}/runtime?mode={mode}")

    def _published_runtime_url(self, mode: str, record_id: str | None = None) -> str:
        url = (
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/{self.form_id}/runtime?mode={mode}"
        )
        if record_id is not None:
            url = f"{url}&recordId={record_id}"
        return url

    def _layout(self, form_id: str, *, name: str = "Request form") -> dict:
        return {
            "formatVersion": 1,
            "formId": form_id,
            "entityId": self.entity_id,
            "name": name,
            "modes": ["create", "edit", "view"],
            "layout": [
                {
                    "id": str(uuid4()),
                    "kind": "section",
                    "label": "Request",
                    "children": [
                        {
                            "id": str(uuid4()),
                            "kind": "field",
                            "fieldId": self.title_id,
                            "span": 12,
                        },
                        {
                            "id": str(uuid4()),
                            "kind": "field",
                            "fieldId": self.salary_id,
                            "span": 12,
                        },
                        {
                            "id": str(uuid4()),
                            "kind": "field",
                            "fieldId": self.notes_id,
                            "span": 12,
                        },
                    ],
                }
            ],
        }

    def _publish(self) -> None:
        published = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/publish",
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        self.published_version_id = published.json()["version"]["id"]

    def test_publish_freezes_form_and_runtime_applies_defaults_and_masks(self) -> None:
        unpublished = self.employee_client.get(self._published_runtime_url("create"))
        self.assertEqual(unpublished.status_code, 404, unpublished.content)

        draft = self.builder_client.get(self._draft_runtime_url("create"))
        self.assertEqual(draft.status_code, 200, draft.content)
        self.assertEqual(draft.json()["source"], "draft")
        self.assertEqual(draft.json()["values"][self.title_id], "Draft title")
        self.assertEqual(
            {field["id"] for field in draft.json()["fields"]},
            {self.title_id, self.salary_id, self.notes_id},
        )
        employee_draft = self.employee_client.get(self._draft_runtime_url("create"))
        self.assertEqual(employee_draft.status_code, 403)

        self._publish()
        bind_tenant(self.organization)
        form = Form.objects.get(pk=self.form_id)
        self.assertIsNotNone(form.active_version_id)
        version = ApplicationVersion.objects.get(pk=self.published_version_id)
        self.assertEqual(version.manifest["formVersions"][0]["formId"], self.form_id)

        created_runtime = self.employee_client.get(self._published_runtime_url("create"))
        self.assertEqual(created_runtime.status_code, 200, created_runtime.content)
        payload = created_runtime.json()
        self.assertEqual(payload["source"], "published")
        self.assertEqual(payload["mode"], "create")
        self.assertEqual(payload["values"][self.title_id], "Draft title")
        self.assertNotIn(self.salary_id, payload["values"])
        self.assertEqual(
            {field["id"] for field in payload["fields"]},
            {self.title_id, self.notes_id},
        )
        notes = next(field for field in payload["fields"] if field["id"] == self.notes_id)
        self.assertTrue(notes["readOnly"])
        self.assertEqual(notes["access"], "read")
        self.assertNotIn("Salary", str(payload))
        self.assertNotIn("hidden-default", str(payload))

        bind_tenant(self.organization)
        entity = Entity.objects.get(pk=self.entity_id)
        hidden_write = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": str(entity.active_version_id),
                "data": {self.title_id: "Paper", self.salary_id: "1"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(hidden_write.status_code, 400, hidden_write.content)
        self.assertNotIn(self.salary_id, hidden_write.content.decode())
        self.assertNotIn("Salary", hidden_write.content.decode())

        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": str(entity.active_version_id),
                "data": {self.title_id: "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]

        viewed = self.employee_client.get(self._published_runtime_url("view", record_id))
        self.assertEqual(viewed.status_code, 200, viewed.content)
        self.assertEqual(viewed.json()["mode"], "view")
        self.assertEqual(viewed.json()["values"][self.title_id], "Paper")
        self.assertTrue(all(field["readOnly"] for field in viewed.json()["fields"]))
        self.assertNotIn(self.salary_id, viewed.json()["values"])

        edited = self.employee_client.get(self._published_runtime_url("edit", record_id))
        self.assertEqual(edited.status_code, 200, edited.content)
        title = next(field for field in edited.json()["fields"] if field["id"] == self.title_id)
        notes = next(field for field in edited.json()["fields"] if field["id"] == self.notes_id)
        self.assertFalse(title["readOnly"])
        self.assertTrue(notes["readOnly"])
        read_only_write = self.employee_client.patch(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}",
            {
                "schemaVersionId": str(entity.active_version_id),
                "expectedRecordVersion": created.json()["record"]["recordVersion"],
                "changes": {self.notes_id: "nope"},
            },
            format="json",
        )
        self.assertEqual(read_only_write.status_code, 400, read_only_write.content)
        self.assertIn(self.notes_id, read_only_write.content.decode())
        hidden_patch = self.employee_client.patch(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}",
            {
                "schemaVersionId": str(entity.active_version_id),
                "expectedRecordVersion": created.json()["record"]["recordVersion"],
                "changes": {self.salary_id: "2"},
            },
            format="json",
        )
        self.assertEqual(hidden_patch.status_code, 400, hidden_patch.content)
        self.assertNotIn(self.salary_id, hidden_patch.content.decode())
        self.assertNotIn("Salary", hidden_patch.content.decode())
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertEqual(stored.data[self.title_id], "Paper")
        self.assertNotEqual(stored.data.get(self.notes_id), "nope")

        builder_denied = self.builder_client.get(self._published_runtime_url("create"))
        self.assertEqual(builder_denied.status_code, 403)
        owner_denied = self.owner_client.get(self._published_runtime_url("view", record_id))
        self.assertEqual(owner_denied.status_code, 403)
        foreign = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/entities/"
            f"{self.entity_id}/forms/{self.form_id}/runtime?mode=create"
        )
        self.assertEqual(foreign.status_code, 404)
        anonymous = APIClient().get(self._published_runtime_url("create"))
        self.assertEqual(anonymous.status_code, 401)
        invalid_mode = self.employee_client.get(self._published_runtime_url("delete"))
        self.assertEqual(invalid_mode.status_code, 400, invalid_mode.content)
        self.assertEqual(invalid_mode.json()["error"]["code"], "VALIDATION_FAILED")

        renamed = self.builder_client.patch(
            self._forms_url(f"/{self.form_id}"),
            {
                "expectedDraftRevision": self.form_revision,
                "definition": self._layout(self.form_id, name="Draft rename"),
            },
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.form_revision = renamed.json()["form"]["draftRevision"]
        self.draft_revision = renamed.json()["draftRevision"]
        published_after_edit = self.employee_client.get(self._published_runtime_url("create"))
        self.assertEqual(published_after_edit.json()["name"], "Request form")
        draft_after_edit = self.builder_client.get(self._draft_runtime_url("create"))
        self.assertEqual(draft_after_edit.json()["name"], "Draft rename")

        first_version_id = self.published_version_id
        self._publish()
        rolled = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/rollback",
            {"expectedDraftRevision": self.draft_revision, "versionId": first_version_id},
            format="json",
        )
        self.assertEqual(rolled.status_code, 200, rolled.content)
        restored = self.employee_client.get(self._published_runtime_url("create"))
        self.assertEqual(restored.status_code, 200, restored.content)
        self.assertEqual(restored.json()["name"], "Request form")
        bind_tenant(self.organization)
        form = Form.objects.get(pk=self.form_id)
        first = ApplicationVersion.objects.get(pk=first_version_id)
        self.assertEqual(
            str(form.active_version_id),
            first.manifest["formVersions"][0]["versionId"],
        )

    def _eq_title(self, value: str) -> dict:
        return {
            "formatVersion": 1,
            "expression": {
                "op": "eq",
                "left": {"fieldId": self.title_id},
                "right": {"type": "text", "value": value},
            },
        }

    def _patch_field(self, field_id: str, payload: dict) -> None:
        patched = self.builder_client.patch(
            self._fields_url(f"/{field_id}"),
            {"expectedDraftRevision": self.draft_revision, **payload},
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.draft_revision = patched.json()["draftRevision"]

    def test_runtime_returns_readable_rules_and_hides_unreadable_dependencies(self) -> None:
        self._patch_field(
            self.notes_id,
            {
                "validation": [
                    {"kind": "visibleWhen", "condition": self._eq_title("Show notes")},
                    {
                        "kind": "requiredWhen",
                        "condition": self._eq_title("Show notes"),
                    },
                    {
                        "kind": "constraint",
                        "condition": {
                            "formatVersion": 1,
                            "expression": {
                                "op": "ne",
                                "left": {"fieldId": self.notes_id},
                                "right": {"type": "text", "value": ""},
                            },
                        },
                        "message": "Notes cannot be blank when shown.",
                    },
                ]
            },
        )
        self._patch_field(
            self.title_id,
            {
                "validation": [
                    {
                        "kind": "readOnlyWhen",
                        "condition": self._eq_title("Lock title"),
                    }
                ]
            },
        )
        draft = self.builder_client.get(self._draft_runtime_url("create"))
        self.assertEqual(draft.status_code, 200, draft.content)
        notes = next(field for field in draft.json()["fields"] if field["id"] == self.notes_id)
        self.assertEqual(
            [rule["kind"] for rule in notes["validation"]],
            ["visibleWhen", "requiredWhen", "constraint"],
        )
        title = next(field for field in draft.json()["fields"] if field["id"] == self.title_id)
        self.assertEqual(title["validation"][0]["kind"], "readOnlyWhen")

        self._publish()
        published = self.employee_client.get(self._published_runtime_url("create"))
        self.assertEqual(published.status_code, 200, published.content)
        published_notes = next(
            field for field in published.json()["fields"] if field["id"] == self.notes_id
        )
        self.assertEqual(published_notes["validation"][0]["kind"], "visibleWhen")
        self.assertNotIn(self.salary_id, str(published.json()["fields"]))

    def test_runtime_omits_fields_whose_visibility_depends_on_unreadable_fields(self) -> None:
        hidden_dep = {
            "formatVersion": 1,
            "expression": {
                "op": "eq",
                "left": {"fieldId": self.salary_id},
                "right": {"type": "text", "value": "secret"},
            },
        }
        self._patch_field(
            self.notes_id,
            {"validation": [{"kind": "visibleWhen", "condition": hidden_dep}]},
        )
        builder_draft = self.builder_client.get(self._draft_runtime_url("create"))
        self.assertEqual(builder_draft.status_code, 200, builder_draft.content)
        self.assertIn(self.notes_id, {field["id"] for field in builder_draft.json()["fields"]})
        self._publish()
        closed = self.employee_client.get(self._published_runtime_url("create"))
        self.assertEqual(closed.status_code, 200, closed.content)
        self.assertNotIn(self.notes_id, {field["id"] for field in closed.json()["fields"]})
        self.assertNotIn(self.salary_id, closed.content.decode())
        self.assertNotIn("Salary", closed.content.decode())

    def test_runtime_projects_lookup_targets_and_marks_missing_values(self) -> None:
        vendor = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Vendor"},
            format="json",
        )
        self.assertEqual(vendor.status_code, 201, vendor.content)
        vendor_id = vendor.json()["entity"]["id"]
        self.draft_revision = vendor.json()["draftRevision"]
        vendor_name = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities/{vendor_id}/fields",
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Name",
                "fieldType": "text",
                "searchable": True,
            },
            format="json",
        )
        self.assertEqual(vendor_name.status_code, 201, vendor_name.content)
        self.draft_revision = vendor_name.json()["draftRevision"]
        lookup = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Vendor",
                "fieldType": "lookup",
                "configuration": {"targetEntityId": vendor_id},
            },
            format="json",
        )
        self.assertEqual(lookup.status_code, 201, lookup.content)
        lookup_id = lookup.json()["field"]["id"]
        self.draft_revision = lookup.json()["draftRevision"]
        approver = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Approver",
                "fieldType": "user",
            },
            format="json",
        )
        self.assertEqual(approver.status_code, 201, approver.content)
        approver_id = approver.json()["field"]["id"]
        self.draft_revision = approver.json()["draftRevision"]
        form = self.builder_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Lookup form"},
            format="json",
        )
        self.assertEqual(form.status_code, 201, form.content)
        form_id = form.json()["form"]["id"]
        form_revision = form.json()["form"]["draftRevision"]
        self.draft_revision = form.json()["draftRevision"]
        saved = self.builder_client.patch(
            self._forms_url(f"/{form_id}"),
            {
                "expectedDraftRevision": form_revision,
                "definition": {
                    "formatVersion": 1,
                    "formId": form_id,
                    "entityId": self.entity_id,
                    "name": "Lookup form",
                    "modes": ["create", "edit", "view"],
                    "layout": [
                        {
                            "id": str(uuid4()),
                            "kind": "field",
                            "fieldId": lookup_id,
                            "span": 12,
                        },
                        {
                            "id": str(uuid4()),
                            "kind": "field",
                            "fieldId": approver_id,
                            "span": 12,
                        },
                    ],
                },
            },
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        self.draft_revision = saved.json()["draftRevision"]
        draft = self.builder_client.get(
            self._forms_url(f"/{form_id}/runtime?mode=create"),
        )
        self.assertEqual(draft.status_code, 200, draft.content)
        draft_lookup = next(field for field in draft.json()["fields"] if field["id"] == lookup_id)
        self.assertEqual(draft_lookup["configuration"]["targetEntityId"], vendor_id)
        self.assertEqual(draft.json()["lookups"], {})

        self._publish()
        bind_tenant(self.organization)
        vendor_entity = Entity.objects.get(pk=vendor_id)
        created_vendor = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{vendor_id}/records",
            {
                "schemaVersionId": str(vendor_entity.active_version_id),
                "data": {vendor_name.json()["field"]["id"]: "Acme"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created_vendor.status_code, 201, created_vendor.content)
        vendor_record_id = created_vendor.json()["record"]["id"]
        bind_tenant(self.organization)
        request_entity = Entity.objects.get(pk=self.entity_id)
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": str(request_entity.active_version_id),
                "data": {
                    self.title_id: "Paper",
                    lookup_id: vendor_record_id,
                    approver_id: str(self.employee.id),
                },
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        viewed = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/{form_id}/runtime?mode=view&recordId={record_id}",
        )
        self.assertEqual(viewed.status_code, 200, viewed.content)
        self.assertEqual(viewed.json()["lookups"][lookup_id]["label"], "Acme")
        self.assertFalse(viewed.json()["lookups"][lookup_id]["missing"])
        self.assertEqual(viewed.json()["lookups"][approver_id]["label"], self.employee.email)

        bind_tenant(self.organization)
        EntityRecord.objects.filter(pk=vendor_record_id).update(deleted_at=timezone.now())
        missing = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/{form_id}/runtime?mode=view&recordId={record_id}",
        )
        self.assertEqual(missing.status_code, 200, missing.content)
        self.assertTrue(missing.json()["lookups"][lookup_id]["missing"])
        self.assertIsNone(missing.json()["lookups"][lookup_id]["label"])
        self.assertNotIn("Acme", missing.content.decode())

    def test_unpublished_application_rejects_create_runtime(self) -> None:
        self._publish()
        unpublished = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/unpublish",
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(unpublished.status_code, 200, unpublished.content)
        denied = self.employee_client.get(self._published_runtime_url("create"))
        self.assertEqual(denied.status_code, 400, denied.content)
        bind_tenant(self.organization)
        entity = Entity.objects.get(pk=self.entity_id)
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": str(entity.active_version_id),
                "data": {self.title_id: "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 400, created.content)

    def test_published_runtime_uses_configured_form_selection(self) -> None:
        second = self.builder_client.post(
            self._forms_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Approval form"},
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.content)
        second_id = second.json()["form"]["id"]
        self.draft_revision = second.json()["draftRevision"]
        saved_form = self.builder_client.patch(
            self._forms_url(f"/{second_id}"),
            {
                "expectedDraftRevision": second.json()["form"]["draftRevision"],
                "definition": self._layout(second_id, name="Approval form"),
            },
            format="json",
        )
        self.assertEqual(saved_form.status_code, 200, saved_form.content)
        self.draft_revision = saved_form.json()["draftRevision"]
        selection = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {
                    "formatVersion": 1,
                    "actions": {
                        "create": self.form_id,
                        "edit": second_id,
                        "view": second_id,
                    },
                    "views": [],
                },
            },
            format="json",
        )
        self.assertEqual(selection.status_code, 200, selection.content)
        self.draft_revision = selection.json()["draftRevision"]
        self._publish()
        bind_tenant(self.organization)
        version = ApplicationVersion.objects.get(pk=self.published_version_id)
        frozen = version.manifest["formSelections"][0]
        self.assertEqual(frozen["entityId"], self.entity_id)
        self.assertEqual(frozen["actions"]["create"], self.form_id)
        self.assertEqual(frozen["actions"]["edit"], second_id)

        published_selection = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/form-selection"
        )
        self.assertEqual(published_selection.status_code, 200, published_selection.content)
        self.assertEqual(published_selection.json()["selection"]["actions"]["view"], second_id)

        created_runtime = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/runtime?mode=create"
        )
        self.assertEqual(created_runtime.status_code, 200, created_runtime.content)
        self.assertEqual(created_runtime.json()["formId"], self.form_id)

        bind_tenant(self.organization)
        entity = Entity.objects.get(pk=self.entity_id)
        record = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {
                "schemaVersionId": str(entity.active_version_id),
                "data": {self.title_id: "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(record.status_code, 201, record.content)
        record_id = record.json()["record"]["id"]
        viewed = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/runtime?mode=view&recordId={record_id}"
        )
        self.assertEqual(viewed.status_code, 200, viewed.content)
        self.assertEqual(viewed.json()["formId"], second_id)

        later = self.builder_client.patch(
            self._entities_url(f"/{self.entity_id}/form-selection"),
            {
                "expectedDraftRevision": self.draft_revision,
                "selection": {
                    "formatVersion": 1,
                    "actions": {
                        "create": second_id,
                        "edit": second_id,
                        "view": second_id,
                    },
                    "views": [],
                },
            },
            format="json",
        )
        self.assertEqual(later.status_code, 200, later.content)
        self.draft_revision = later.json()["draftRevision"]
        unchanged = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/runtime?mode=create"
        )
        self.assertEqual(unchanged.status_code, 200, unchanged.content)
        self.assertEqual(unchanged.json()["formId"], self.form_id)

        builder_denied = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/form-selection"
        )
        self.assertEqual(builder_denied.status_code, 403)
        foreign = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/entities/{self.entity_id}/form-selection"
        )
        self.assertEqual(foreign.status_code, 404)
        foreign_runtime = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/entities/"
            f"{self.entity_id}/forms/runtime?mode=create"
        )
        self.assertEqual(foreign_runtime.status_code, 404)
        anonymous = APIClient().get(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/form-selection"
        )
        self.assertEqual(anonymous.status_code, 401)

        first_version_id = self.published_version_id
        self._publish()
        republished = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/runtime?mode=create"
        )
        self.assertEqual(republished.status_code, 200, republished.content)
        self.assertEqual(republished.json()["formId"], second_id)
        rolled = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/rollback",
            {"expectedDraftRevision": self.draft_revision, "versionId": first_version_id},
            format="json",
        )
        self.assertEqual(rolled.status_code, 200, rolled.content)
        restored = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/"
            f"{self.entity_id}/forms/runtime?mode=create"
        )
        self.assertEqual(restored.status_code, 200, restored.content)
        self.assertEqual(restored.json()["formId"], self.form_id)
