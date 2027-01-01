import json
from pathlib import Path
from uuid import UUID

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.field_dependencies import scan_field_dependencies
from entities.models import Entity, EntityField, EntityVersion
from forms.services import create_form
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant
from views.definition import parse_view_definition
from views.models import View, ViewVersion
from views.schema import validate_view_definition, view_checksum
from views.services import create_view, freeze_view_version, replace_view_draft

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "view-definition.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class ViewDefinitionFixtureTests(SimpleTestCase):
    def test_shared_fixture_parses_valid_view_and_rejects_invalid_documents(self) -> None:
        payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(payload["formatVersion"], 1)
        parsed = parse_view_definition(payload["valid"])
        self.assertEqual(parsed["viewId"], "66666666-6666-4666-8666-666666666666")
        self.assertEqual(parsed["kind"], "grid")
        for item in payload["invalid"]:
            with self.subTest(item["id"]):
                with self.assertRaises(ValidationError):
                    parse_view_definition(item["document"])


class ViewSchemaTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("view-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="View Org",
            slug="view-org",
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
        self.form = create_form(
            organization=self.organization,
            entity=self.entity,
            name="Purchase request",
            alias="purchase-request",
            definition={
                "formatVersion": 1,
                "name": "Purchase request",
                "modes": ["create", "edit", "view"],
                "layout": [
                    {
                        "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3",
                        "kind": "field",
                        "fieldId": str(self.title.id),
                        "span": 12,
                    }
                ],
            },
        )

    def _definition(self, view_id: UUID | None = None, **overrides) -> dict:  # type: ignore[no-untyped-def]
        payload = {
            "formatVersion": 1,
            "entityId": str(self.entity.id),
            "name": "Open requests",
            "kind": "grid",
            "columns": [
                {"fieldId": str(self.title.id), "label": "Title"},
                {"fieldId": str(self.amount.id), "label": ""},
            ],
            "sort": [{"fieldId": str(self.amount.id), "direction": "desc"}],
            "filter": {
                "op": "gte",
                "left": {"fieldId": str(self.amount.id)},
                "right": {"type": "currency", "value": "50000.00"},
            },
            "actions": ["create", "edit", "view"],
            "forms": {
                "create": str(self.form.id),
                "edit": str(self.form.id),
                "view": None,
            },
        }
        if view_id is not None:
            payload["viewId"] = str(view_id)
        payload.update(overrides)
        return payload

    def test_view_version_is_separate_from_entity_schema(self) -> None:
        created = create_view(
            organization=self.organization,
            entity=self.entity,
            name="Open requests",
            alias="open-requests",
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
        frozen = freeze_view_version(
            actor=self.owner,
            organization=self.organization,
            view=created,
        )
        self.assertNotEqual(frozen.id, entity_version.id)
        self.assertEqual(frozen.schema["viewId"], str(created.id))
        self.assertNotIn("fields", frozen.schema)
        self.assertNotIn("fieldType", json.dumps(frozen.schema))
        self.title.label = "Request title"
        self.title.save()
        frozen.refresh_from_db()
        self.assertEqual(frozen.schema["columns"][0]["fieldId"], str(self.title.id))
        created.refresh_from_db()
        replace_view_draft(
            organization=self.organization,
            view_id=created.id,
            definition=self._definition(created.id, name="Updated requests"),
            expected_draft_revision=created.draft_revision,
        )
        frozen.refresh_from_db()
        self.assertEqual(frozen.schema["name"], "Open requests")
        self.assertEqual(frozen.checksum, view_checksum(frozen.schema))

    def test_unknown_and_archived_field_ids_are_rejected(self) -> None:
        view = View(
            organization=self.organization,
            application=self.application,
            entity=self.entity,
            name="Open requests",
            alias="open-requests",
        )
        unknown = self._definition(view.id)
        unknown["viewId"] = str(view.id)
        unknown["columns"][0]["fieldId"] = "99999999-9999-4999-8999-999999999999"
        with self.assertRaises(ValidationError):
            validate_view_definition(
                unknown,
                organization=self.organization,
                entity=self.entity,
                view_id=view.id,
            )
        self.amount.status = EntityField.Status.ARCHIVED
        self.amount.save()
        with self.assertRaises(ValidationError):
            validate_view_definition(
                self._definition(view.id),
                organization=self.organization,
                entity=self.entity,
                view_id=view.id,
            )

    def test_field_dependency_scan_reports_view_references(self) -> None:
        created = create_view(
            organization=self.organization,
            entity=self.entity,
            name="Open requests",
            alias="open-requests",
            definition=self._definition(),
        )
        report = scan_field_dependencies(
            organization=self.organization,
            entity=self.entity,
            field=self.amount,
        )
        self.assertEqual(report["views"], [{"id": str(created.id), "alias": "open-requests"}])
        self.assertFalse(report["canArchive"])

    def test_published_view_versions_cannot_be_modified(self) -> None:
        created = create_view(
            organization=self.organization,
            entity=self.entity,
            name="Open requests",
            alias="open-requests",
            definition=self._definition(),
        )
        frozen = freeze_view_version(
            actor=self.owner,
            organization=self.organization,
            view=created,
        )
        frozen.checksum = "sha256:mutated"
        with self.assertRaises(ValidationError):
            frozen.save()
        with self.assertRaises(ValidationError):
            frozen.delete()
        self.assertEqual(ViewVersion.objects.filter(view=created).count(), 1)
