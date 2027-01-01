from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditEvent
from entities.models import EntityField, EntityFieldOption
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


class EntityFieldApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("field-api-owner@example.com", self.password)
        self.builder = _activate_user("field-api-builder@example.com", self.password)
        self.employee = _activate_user("field-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Field API Org",
            slug="field-api-org",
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
        self.other_owner = _activate_user("field-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Field API Other",
            slug="field-api-other",
        )

    def _entities_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities{suffix}"
        )

    def _fields_url(self, suffix: str = "") -> str:
        return self._entities_url(f"/{self.entity_id}/fields{suffix}")

    def test_builder_creates_updates_reorders_fields_and_options(self) -> None:
        created = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Title",
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        title = created.json()["field"]
        self.assertEqual(title["alias"], "title")
        self.assertEqual(title["sortOrder"], 0)
        self.assertEqual(created.json()["draftRevision"], self.draft_revision + 1)
        bind_tenant(self.organization)
        self.assertEqual(
            set(
                FieldPermission.objects.filter(field_id=title["id"]).values_list(
                    "role__key",
                    "access",
                )
            ),
            {("employee", "write"), ("manager", "read"), ("auditor", "read")},
        )
        self.draft_revision = created.json()["draftRevision"]

        amount = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Amount",
                "fieldType": "currency",
                "required": True,
            },
            format="json",
        )
        self.assertEqual(amount.status_code, 201, amount.content)
        self.assertEqual(amount.json()["field"]["configuration"]["scale"], 2)
        self.draft_revision = amount.json()["draftRevision"]

        choice = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Department",
                "fieldType": "dropdown",
            },
            format="json",
        )
        self.assertEqual(choice.status_code, 201, choice.content)
        field_id = choice.json()["field"]["id"]
        self.draft_revision = choice.json()["draftRevision"]

        option = self.builder_client.post(
            self._fields_url(f"/{field_id}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Operations"},
            format="json",
        )
        self.assertEqual(option.status_code, 201, option.content)
        option_id = option.json()["option"]["id"]
        self.draft_revision = option.json()["draftRevision"]
        second = self.builder_client.post(
            self._fields_url(f"/{field_id}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Finance"},
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.content)
        second_id = second.json()["option"]["id"]
        self.draft_revision = second.json()["draftRevision"]

        renamed = self.builder_client.patch(
            self._fields_url(f"/{field_id}/options/{option_id}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Ops"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()["option"]["id"], option_id)
        self.assertEqual(renamed.json()["option"]["label"], "Ops")
        self.draft_revision = renamed.json()["draftRevision"]

        reordered_options = self.builder_client.post(
            self._fields_url(f"/{field_id}/options/reorder"),
            {
                "expectedDraftRevision": self.draft_revision,
                "optionIds": [second_id, option_id],
            },
            format="json",
        )
        self.assertEqual(reordered_options.status_code, 200, reordered_options.content)
        self.assertEqual(
            [item["id"] for item in reordered_options.json()["options"]],
            [second_id, option_id],
        )
        self.draft_revision = reordered_options.json()["draftRevision"]

        listed = self.builder_client.get(self._fields_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(
            [item["alias"] for item in listed.json()["fields"]],
            ["title", "amount", "department"],
        )

        updated = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Request title",
                "searchable": True,
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["field"]["label"], "Request title")
        self.assertEqual(updated.json()["field"]["alias"], "title")
        self.draft_revision = updated.json()["draftRevision"]

        field_ids = [item["id"] for item in listed.json()["fields"]]
        reordered = self.builder_client.post(
            self._fields_url("/reorder"),
            {
                "expectedDraftRevision": self.draft_revision,
                "fieldIds": list(reversed(field_ids)),
            },
            format="json",
        )
        self.assertEqual(reordered.status_code, 200, reordered.content)
        self.assertEqual(
            [item["alias"] for item in reordered.json()["fields"]],
            ["department", "amount", "title"],
        )

        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.entity.field.create",
                target_id=title["id"],
            ).exists()
        )
        self.assertEqual(
            EntityFieldOption.objects.get(pk=option_id).label,
            "Ops",
        )

    def test_system_lookup_and_invalid_defaults_are_enforced(self) -> None:
        system = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Request number",
                "fieldType": "auto_number",
            },
            format="json",
        )
        self.assertEqual(system.status_code, 201, system.content)
        self.assertTrue(system.json()["field"]["readOnly"])
        self.assertTrue(system.json()["field"]["unique"])
        self.draft_revision = system.json()["draftRevision"]

        lookup = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Related request",
                "fieldType": "lookup",
                "configuration": {"targetEntityId": self.entity_id},
            },
            format="json",
        )
        self.assertEqual(lookup.status_code, 201, lookup.content)
        self.draft_revision = lookup.json()["draftRevision"]

        invalid = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Broken",
                "fieldType": "integer",
                "defaultValue": "5",
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, 400, invalid.content)
        attachment = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "File",
                "fieldType": "attachment",
            },
            format="json",
        )
        self.assertEqual(attachment.status_code, 201, attachment.content)
        configuration = attachment.json()["field"]["configuration"]
        self.assertEqual(configuration["kind"], "file")
        self.assertEqual(
            configuration["allowedTypes"],
            ["application/pdf", "image/png", "image/jpeg"],
        )
        self.assertEqual(configuration["maxFiles"], 5)
        self.draft_revision = attachment.json()["draftRevision"]
        invalid_attachment = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Bad file",
                "fieldType": "attachment",
                "configuration": {"kind": "image", "allowedTypes": ["application/pdf"]},
            },
            format="json",
        )
        self.assertEqual(invalid_attachment.status_code, 400, invalid_attachment.content)

    def test_duplicate_alias_stale_revision_and_authz_are_rejected(self) -> None:
        created = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Title",
                "fieldType": "text",
                "alias": "title",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        duplicate = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Other",
                "fieldType": "text",
                "alias": "title",
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")
        stale = self.builder_client.patch(
            self._fields_url(f"/{created.json()['field']['id']}"),
            {"expectedDraftRevision": 1, "label": "Stale"},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")

        owner_denied = self.owner_client.get(self._fields_url())
        self.assertEqual(owner_denied.status_code, 403)
        employee_denied = self.employee_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Nope",
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(employee_denied.status_code, 403)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/fields"
        )
        self.assertEqual(foreign.status_code, 404)
        missing = self.builder_client.get(self._fields_url(f"/{uuid4()}"))
        self.assertEqual(missing.status_code, 404)

        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200, closed.content)
        listed = self.builder_client.get(self._fields_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        denied = self.builder_client.patch(
            self._fields_url(f"/{created.json()['field']['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Closed"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403, denied.content)
        bind_tenant(self.organization)
        self.assertEqual(EntityField.objects.get(pk=created.json()["field"]["id"]).label, "Title")

    def test_deprecate_archive_and_historical_options_preserve_identity(self) -> None:
        created = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Department",
                "fieldType": "dropdown",
                "alias": "department",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        field_id = created.json()["field"]["id"]
        self.draft_revision = created.json()["draftRevision"]
        first = self.builder_client.post(
            self._fields_url(f"/{field_id}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Operations"},
            format="json",
        )
        self.assertEqual(first.status_code, 201, first.content)
        option_id = first.json()["option"]["id"]
        self.draft_revision = first.json()["draftRevision"]
        second = self.builder_client.post(
            self._fields_url(f"/{field_id}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Finance"},
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.content)
        self.draft_revision = second.json()["draftRevision"]

        deprecated = self.builder_client.patch(
            self._fields_url(f"/{field_id}"),
            {"expectedDraftRevision": self.draft_revision, "status": "deprecated"},
            format="json",
        )
        self.assertEqual(deprecated.status_code, 200, deprecated.content)
        self.assertEqual(deprecated.json()["field"]["status"], "deprecated")
        self.assertEqual(deprecated.json()["field"]["alias"], "department")
        self.draft_revision = deprecated.json()["draftRevision"]

        archived_option = self.builder_client.delete(
            self._fields_url(f"/{field_id}/options/{option_id}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived_option.status_code, 200, archived_option.content)
        self.assertEqual(archived_option.json()["option"]["id"], option_id)
        self.assertEqual(archived_option.json()["option"]["status"], "archived")
        self.draft_revision = archived_option.json()["draftRevision"]

        detail = self.builder_client.get(self._fields_url(f"/{field_id}"))
        self.assertEqual(detail.status_code, 200, detail.content)
        options = detail.json()["field"]["options"]
        self.assertEqual(
            [(item["label"], item["status"]) for item in options],
            [("Finance", "active"), ("Operations", "archived")],
        )
        reused_label = self.builder_client.post(
            self._fields_url(f"/{field_id}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Operations"},
            format="json",
        )
        self.assertEqual(reused_label.status_code, 409, reused_label.content)

        archived = self.builder_client.delete(
            self._fields_url(f"/{field_id}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.assertEqual(archived.json()["field"]["status"], "archived")
        self.assertEqual(archived.json()["field"]["id"], field_id)
        self.draft_revision = archived.json()["draftRevision"]

        listed = self.builder_client.get(self._fields_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(listed.json()["fields"], [])
        self.assertEqual(listed.json()["archivedFields"][0]["id"], field_id)
        self.assertEqual(listed.json()["archivedFields"][0]["alias"], "department")
        historical = self.builder_client.get(self._fields_url(f"/{field_id}"))
        self.assertEqual(historical.status_code, 200, historical.content)
        self.assertEqual(historical.json()["field"]["options"][1]["id"], option_id)
        blocked_update = self.builder_client.patch(
            self._fields_url(f"/{field_id}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Dept"},
            format="json",
        )
        self.assertEqual(blocked_update.status_code, 404, blocked_update.content)
        reused_alias = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Department again",
                "fieldType": "dropdown",
                "alias": "department",
            },
            format="json",
        )
        self.assertEqual(reused_alias.status_code, 409, reused_alias.content)

        system = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Record ID",
                "fieldType": "record_id",
            },
            format="json",
        )
        self.assertEqual(system.status_code, 201, system.content)
        system_archive = self.builder_client.delete(
            self._fields_url(f"/{system.json()['field']['id']}"),
            {"expectedDraftRevision": system.json()["draftRevision"]},
            format="json",
        )
        self.assertEqual(system_archive.status_code, 400, system_archive.content)

        bind_tenant(self.organization)
        stored = EntityField.objects.get(pk=field_id)
        self.assertEqual(stored.status, EntityField.Status.ARCHIVED)
        self.assertEqual(stored.alias, "department")
        self.assertEqual(
            EntityFieldOption.objects.get(pk=option_id).status,
            EntityFieldOption.Status.ARCHIVED,
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.entity.field.archive",
                target_id=field_id,
            ).exists()
        )
