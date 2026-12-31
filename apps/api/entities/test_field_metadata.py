from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from entities.models import EntityField, EntityFieldOption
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


class EntityFieldMetadataSafetyTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("field-meta-owner@example.com", self.password)
        self.builder = _activate_user("field-meta-builder@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Field Meta Org",
            slug="field-meta-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.builder.email,
            role=Membership.Role.MEMBER,
        )
        membership = accept_invitation(
            actor=self.builder,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/{membership.id}/roles",
            {"roleKey": "builder"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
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
        self.other_owner = _activate_user("field-meta-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Field Meta Other",
            slug="field-meta-other",
        )

    def _entities_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities{suffix}"
        )

    def _fields_url(self, suffix: str = "") -> str:
        return self._entities_url(f"/{self.entity_id}/fields{suffix}")

    def _create_field(self, payload: dict) -> dict:
        body = {"expectedDraftRevision": self.draft_revision, **payload}
        created = self.builder_client.post(self._fields_url(), body, format="json")
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["field"]

    def _assert_validation(self, response) -> None:  # type: ignore[no-untyped-def]
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_FAILED")

    def test_malformed_metadata_and_duplicate_keys_are_rejected(self) -> None:
        missing_label = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "",
                "fieldType": "text",
            },
            format="json",
        )
        self._assert_validation(missing_label)
        unknown_type = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Mystery",
                "fieldType": "formula",
            },
            format="json",
        )
        self._assert_validation(unknown_type)
        bad_validation = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Code",
                "fieldType": "text",
                "validation": {"kind": "min"},
            },
            format="json",
        )
        self._assert_validation(bad_validation)
        bad_configuration = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Code",
                "fieldType": "text",
                "configuration": ["maxLength"],
            },
            format="json",
        )
        self._assert_validation(bad_configuration)
        unknown_keys = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Code",
                "fieldType": "text",
                "configuration": {"pattern": ".*"},
            },
            format="json",
        )
        self._assert_validation(unknown_keys)
        unique_multiline = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Notes",
                "fieldType": "multiline",
                "unique": True,
            },
            format="json",
        )
        self._assert_validation(unique_multiline)
        lookup_missing_target = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Vendor",
                "fieldType": "lookup",
            },
            format="json",
        )
        self._assert_validation(lookup_missing_target)
        missing_revision = self.builder_client.post(
            self._fields_url(),
            {"label": "Title", "fieldType": "text"},
            format="json",
        )
        self._assert_validation(missing_revision)

        title = self._create_field({"label": "Title", "fieldType": "text", "alias": "title"})
        duplicate_alias = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Other title",
                "fieldType": "text",
                "alias": "title",
            },
            format="json",
        )
        self.assertEqual(duplicate_alias.status_code, 409, duplicate_alias.content)
        self.assertEqual(duplicate_alias.json()["error"]["code"], "UNIQUE_CONFLICT")

        department = self._create_field({"label": "Department", "fieldType": "dropdown"})
        first_option = self.builder_client.post(
            self._fields_url(f"/{department['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Operations"},
            format="json",
        )
        self.assertEqual(first_option.status_code, 201, first_option.content)
        self.draft_revision = first_option.json()["draftRevision"]
        duplicate_label = self.builder_client.post(
            self._fields_url(f"/{department['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Operations"},
            format="json",
        )
        self.assertEqual(duplicate_label.status_code, 409, duplicate_label.content)
        empty_option = self.builder_client.post(
            self._fields_url(f"/{department['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": ""},
            format="json",
        )
        self._assert_validation(empty_option)
        option_on_text = self.builder_client.post(
            self._fields_url(f"/{title['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Nope"},
            format="json",
        )
        self._assert_validation(option_on_text)
        empty_patch = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self._assert_validation(empty_patch)
        incomplete_reorder = self.builder_client.post(
            self._fields_url("/reorder"),
            {
                "expectedDraftRevision": self.draft_revision,
                "fieldIds": [title["id"]],
            },
            format="json",
        )
        self._assert_validation(incomplete_reorder)
        duplicate_reorder = self.builder_client.post(
            self._fields_url("/reorder"),
            {
                "expectedDraftRevision": self.draft_revision,
                "fieldIds": [title["id"], title["id"]],
            },
            format="json",
        )
        self._assert_validation(duplicate_reorder)

        bind_tenant(self.organization)
        self.assertEqual(EntityField.objects.filter(entity_id=self.entity_id).count(), 2)
        self.assertEqual(
            EntityFieldOption.objects.filter(field_id=department["id"]).count(),
            1,
        )

    def test_default_type_mismatches_and_invalid_option_references(self) -> None:
        mismatches = [
            {"label": "Name", "fieldType": "text", "defaultValue": 12},
            {"label": "Quantity", "fieldType": "integer", "defaultValue": "5"},
            {"label": "Amount", "fieldType": "currency", "defaultValue": 60000},
            {"label": "Required date", "fieldType": "date", "defaultValue": "15/01/2027"},
            {"label": "Confirmed", "fieldType": "boolean", "defaultValue": "true"},
            {"label": "Requester", "fieldType": "user", "defaultValue": "Owner"},
        ]
        for payload in mismatches:
            with self.subTest(fieldType=payload["fieldType"]):
                response = self.builder_client.post(
                    self._fields_url(),
                    {"expectedDraftRevision": self.draft_revision, **payload},
                    format="json",
                )
                self._assert_validation(response)

        department = self._create_field({"label": "Department", "fieldType": "dropdown"})
        priority = self._create_field({"label": "Priority", "fieldType": "radio"})
        operations = self.builder_client.post(
            self._fields_url(f"/{department['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Operations"},
            format="json",
        )
        self.assertEqual(operations.status_code, 201, operations.content)
        operations_id = operations.json()["option"]["id"]
        self.draft_revision = operations.json()["draftRevision"]
        high = self.builder_client.post(
            self._fields_url(f"/{priority['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "High"},
            format="json",
        )
        self.assertEqual(high.status_code, 201, high.content)
        high_id = high.json()["option"]["id"]
        self.draft_revision = high.json()["draftRevision"]

        invalid_defaults = [
            str(uuid4()),
            high_id,
            "Operations",
        ]
        archived = self.builder_client.delete(
            self._fields_url(f"/{department['id']}/options/{operations_id}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.draft_revision = archived.json()["draftRevision"]
        invalid_defaults.append(operations_id)

        for default_value in invalid_defaults:
            with self.subTest(defaultValue=default_value):
                response = self.builder_client.patch(
                    self._fields_url(f"/{department['id']}"),
                    {
                        "expectedDraftRevision": self.draft_revision,
                        "defaultValue": default_value,
                    },
                    format="json",
                )
                self._assert_validation(response)

        restored = self.builder_client.post(
            self._fields_url(f"/{department['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Finance"},
            format="json",
        )
        self.assertEqual(restored.status_code, 201, restored.content)
        finance_id = restored.json()["option"]["id"]
        self.draft_revision = restored.json()["draftRevision"]
        valid_default = self.builder_client.patch(
            self._fields_url(f"/{department['id']}"),
            {"expectedDraftRevision": self.draft_revision, "defaultValue": finance_id},
            format="json",
        )
        self.assertEqual(valid_default.status_code, 200, valid_default.content)
        self.assertEqual(valid_default.json()["field"]["defaultValue"], finance_id)
        self.draft_revision = valid_default.json()["draftRevision"]

        wrong_field_option = self.builder_client.patch(
            self._fields_url(f"/{department['id']}/options/{high_id}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Urgent"},
            format="json",
        )
        self.assertEqual(wrong_field_option.status_code, 404, wrong_field_option.content)
        wrong_field_archive = self.builder_client.delete(
            self._fields_url(f"/{priority['id']}/options/{finance_id}"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(wrong_field_archive.status_code, 404, wrong_field_archive.content)

        bind_tenant(self.organization)
        stored = EntityField.objects.get(pk=department["id"])
        self.assertEqual(stored.default_value, finance_id)
        self.assertEqual(EntityFieldOption.objects.get(pk=high_id).label, "High")
        self.assertEqual(EntityFieldOption.objects.get(pk=finance_id).label, "Finance")

    def test_restricted_field_changes_preserve_identity_and_system_rules(self) -> None:
        title = self._create_field({"label": "Title", "fieldType": "text", "alias": "title"})
        alias_change = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "alias": "request-title",
                "label": "Request title",
            },
            format="json",
        )
        self._assert_validation(alias_change)
        type_change = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "fieldType": "multiline",
            },
            format="json",
        )
        self._assert_validation(type_change)
        archived_status = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "status": "archived"},
            format="json",
        )
        self._assert_validation(archived_status)

        renamed = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Request title"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()["field"]["alias"], "title")
        self.assertEqual(renamed.json()["field"]["fieldType"], "text")
        self.draft_revision = renamed.json()["draftRevision"]

        system = self._create_field({"label": "Request number", "fieldType": "auto_number"})
        writable = self.builder_client.patch(
            self._fields_url(f"/{system['id']}"),
            {
                "expectedDraftRevision": self.draft_revision,
                "readOnly": False,
                "unique": False,
            },
            format="json",
        )
        self.assertEqual(writable.status_code, 200, writable.content)
        self.assertTrue(writable.json()["field"]["readOnly"])
        self.assertTrue(writable.json()["field"]["unique"])
        self.draft_revision = writable.json()["draftRevision"]
        system_default = self.builder_client.patch(
            self._fields_url(f"/{system['id']}"),
            {"expectedDraftRevision": self.draft_revision, "defaultValue": "PR-0001"},
            format="json",
        )
        self._assert_validation(system_default)
        system_deprecate = self.builder_client.patch(
            self._fields_url(f"/{system['id']}"),
            {"expectedDraftRevision": self.draft_revision, "status": "deprecated"},
            format="json",
        )
        self._assert_validation(system_deprecate)

        department = self._create_field({"label": "Department", "fieldType": "dropdown"})
        option = self.builder_client.post(
            self._fields_url(f"/{department['id']}/options"),
            {"expectedDraftRevision": self.draft_revision, "label": "Operations"},
            format="json",
        )
        self.assertEqual(option.status_code, 201, option.content)
        option_id = option.json()["option"]["id"]
        self.draft_revision = option.json()["draftRevision"]

        bind_tenant(self.organization)
        stored_title = EntityField.objects.get(pk=title["id"])
        stored_title.alias = "request-title"
        with self.assertRaises(ValidationError):
            stored_title.save()
        stored_title.refresh_from_db()
        self.assertEqual(stored_title.alias, "title")
        stored_title.field_type = EntityField.FieldType.MULTILINE
        with self.assertRaises(ValidationError):
            stored_title.save()
        stored_title.refresh_from_db()
        self.assertEqual(stored_title.field_type, EntityField.FieldType.TEXT)
        stored_option = EntityFieldOption.objects.get(pk=option_id)
        stored_option.field_id = title["id"]
        with self.assertRaises(ValidationError):
            stored_option.save()
        stored_option.refresh_from_db()
        self.assertEqual(str(stored_option.field_id), department["id"])
        stored_system = EntityField.objects.get(pk=system["id"])
        self.assertTrue(stored_system.read_only)
        self.assertTrue(stored_system.unique)
        self.assertIsNone(stored_system.default_value)
        self.assertEqual(stored_system.status, EntityField.Status.ACTIVE)
