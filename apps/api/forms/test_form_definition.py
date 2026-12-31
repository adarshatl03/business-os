import json
from pathlib import Path
from uuid import UUID

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from forms.layout import parse_form_definition
from forms.models import Form, FormVersion
from forms.schema import form_checksum, validate_form_definition
from forms.services import create_form, freeze_form_version, replace_form_draft
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "form-definition.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class FormDefinitionFixtureTests(SimpleTestCase):
    def test_shared_fixture_parses_valid_layout_and_rejects_invalid_documents(self) -> None:
        payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(payload["formatVersion"], 1)
        parsed = parse_form_definition(payload["valid"])
        self.assertEqual(parsed["formId"], "55555555-5555-4555-8555-555555555555")
        self.assertEqual(parsed["layout"][0]["kind"], "section")
        for item in payload["invalid"]:
            with self.subTest(item["id"]):
                with self.assertRaises(ValidationError):
                    parse_form_definition(item["document"])


class FormSchemaTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("form-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Form Org",
            slug="form-org",
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        self.application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=self.application,
            name="Request",
            alias="request",
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            configuration={"currency": "INR", "scale": 2},
        )

    def _definition(self, form_id: UUID | None = None, **overrides) -> dict:  # type: ignore[no-untyped-def]
        payload = {
            "formatVersion": 1,
            "entityId": str(self.entity.id),
            "name": "Purchase request",
            "modes": ["create", "edit", "view"],
            "layout": [
                {
                    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3",
                    "kind": "field",
                    "fieldId": str(self.title.id),
                    "span": 12,
                },
                {
                    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa5",
                    "kind": "field",
                    "fieldId": str(self.amount.id),
                    "span": 6,
                },
            ],
        }
        if form_id is not None:
            payload["formId"] = str(form_id)
        payload.update(overrides)
        return payload

    def test_form_version_is_separate_from_entity_schema(self) -> None:
        created = create_form(
            organization=self.organization,
            entity=self.entity,
            name="Purchase request",
            alias="purchase-request",
            definition=self._definition(),
        )
        entity_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"formatVersion": 1, "entityId": str(self.entity.id), "fields": []},
            checksum="sha256:entity-1",
            published_at=timezone.now(),
        )
        frozen = freeze_form_version(
            actor=self.owner,
            organization=self.organization,
            form=created,
        )
        self.assertNotEqual(frozen.id, entity_version.id)
        self.assertEqual(frozen.schema["formId"], str(created.id))
        self.assertNotIn("fields", frozen.schema)
        self.assertNotIn("fieldType", json.dumps(frozen.schema))
        self.title.label = "Request title"
        self.title.save()
        frozen.refresh_from_db()
        self.assertEqual(frozen.schema["layout"][0]["fieldId"], str(self.title.id))
        created.refresh_from_db()
        updated_definition = self._definition(created.id, name="Updated request")
        replace_form_draft(
            organization=self.organization,
            form_id=created.id,
            definition=updated_definition,
            expected_draft_revision=created.draft_revision,
        )
        frozen.refresh_from_db()
        self.assertEqual(frozen.schema["name"], "Purchase request")
        self.assertEqual(frozen.checksum, form_checksum(frozen.schema))

    def test_unknown_and_archived_field_ids_are_rejected(self) -> None:
        form = Form(
            organization=self.organization,
            application=self.application,
            entity=self.entity,
            name="Purchase request",
            alias="purchase-request",
        )
        unknown = self._definition(form.id)
        unknown["formId"] = str(form.id)
        unknown["layout"][0]["fieldId"] = "99999999-9999-4999-8999-999999999999"
        with self.assertRaises(ValidationError):
            validate_form_definition(
                unknown,
                organization=self.organization,
                entity=self.entity,
                form_id=form.id,
            )
        self.amount.status = EntityField.Status.ARCHIVED
        self.amount.save()
        with self.assertRaises(ValidationError):
            validate_form_definition(
                self._definition(form.id),
                organization=self.organization,
                entity=self.entity,
                form_id=form.id,
            )

    def test_published_form_versions_cannot_be_modified(self) -> None:
        created = create_form(
            organization=self.organization,
            entity=self.entity,
            name="Purchase request",
            alias="purchase-request",
            definition={
                "formatVersion": 1,
                "name": "Purchase request",
                "modes": ["create"],
                "layout": [],
            },
        )
        frozen = freeze_form_version(
            actor=self.owner,
            organization=self.organization,
            form=created,
        )
        frozen.checksum = "sha256:mutated"
        with self.assertRaises(ValidationError):
            frozen.save()
        with self.assertRaises(ValidationError):
            frozen.delete()
        self.assertEqual(FormVersion.objects.filter(form=created).count(), 1)
