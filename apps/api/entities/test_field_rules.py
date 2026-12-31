from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.field_rules import normalize_field_validation
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from records.validation import validate_record_write
from records.writes import apply_create_defaults
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class FieldRuleTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("field-rule-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Field Rule Org",
            slug="field-rule-org",
        )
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
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            configuration={"currency": "INR", "precision": 18, "scale": 2, "minValue": "0.00"},
        )
        self.note = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="note",
            label="Note",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.code = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="code",
            label="Code",
            field_type=EntityField.FieldType.TEXT,
            configuration={
                "minLength": 0,
                "maxLength": 20,
                "trim": True,
                "pattern": "^[A-Z]+$",
            },
        )

    def _threshold(self) -> dict:
        return {
            "formatVersion": 1,
            "expression": {
                "op": "gt",
                "left": {"fieldId": str(self.amount.id)},
                "right": {"type": "currency", "value": "50000.00"},
            },
        }

    def test_pattern_and_conditional_rules_are_enforced_on_write(self) -> None:
        self.note.validation = [
            {"kind": "requiredWhen", "condition": self._threshold()},
            {
                "kind": "constraint",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "or",
                        "args": [
                            {
                                "op": "lte",
                                "left": {"fieldId": str(self.amount.id)},
                                "right": {"type": "currency", "value": "50000.00"},
                            },
                            {
                                "op": "eq",
                                "left": {"fieldId": str(self.note.id)},
                                "right": {"type": "text", "value": "Finance review"},
                            },
                        ],
                    },
                },
                "message": "High-value requests need a finance note.",
            },
        ]
        self.note.save()
        canonical = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            payload={
                str(self.amount.id): "100.00",
                str(self.code.id): "ABC",
            },
        )
        self.assertEqual(canonical[str(self.code.id)], "ABC")
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                payload={
                    str(self.amount.id): "60000.00",
                    str(self.code.id): "ABC",
                },
            )
        accepted = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            payload={
                str(self.amount.id): "60000.00",
                str(self.note.id): "Finance review",
                str(self.code.id): "ABC",
            },
        )
        self.assertEqual(accepted[str(self.note.id)], "Finance review")
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                payload={
                    str(self.amount.id): "100.00",
                    str(self.code.id): "abc",
                },
            )

    def test_readonly_when_rejects_changed_values(self) -> None:
        self.code.validation = [{"kind": "readOnlyWhen", "condition": self._threshold()}]
        self.code.save()
        stored = {str(self.amount.id): "60000.00", str(self.code.id): "ABC"}
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                payload={str(self.amount.id): "60000.00", str(self.code.id): "XYZ"},
                stored=stored,
            )
        unchanged = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            payload=stored,
            stored=stored,
        )
        self.assertEqual(unchanged[str(self.code.id)], "ABC")

    def test_unsafe_pattern_and_unknown_rule_kind_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="bad-pattern",
                label="Bad pattern",
                field_type=EntityField.FieldType.TEXT,
                configuration={
                    "minLength": 0,
                    "maxLength": 20,
                    "trim": True,
                    "pattern": "(A+)+",
                },
            )
        with self.assertRaises(ValidationError):
            normalize_field_validation([{"kind": "javascript", "condition": self._threshold()}])

    def test_hidden_values_are_retained_and_hidden_writes_are_rejected(self) -> None:
        schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:field-rules-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.note.validation = [
            {
                "kind": "visibleWhen",
                "condition": self._threshold(),
            },
            {
                "kind": "defaultWhen",
                "condition": self._threshold(),
                "value": "Finance review",
            },
        ]
        self.note.required = True
        self.note.save()
        low = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            payload={str(self.amount.id): "100.00", str(self.code.id): "ABC"},
        )
        self.assertNotIn(str(self.note.id), low)
        with self.assertRaises(ValidationError) as hidden_write:
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                payload={
                    str(self.amount.id): "100.00",
                    str(self.note.id): "sneak",
                    str(self.code.id): "ABC",
                },
            )
        self.assertIn("retained", str(hidden_write.exception).lower())
        stored = {
            str(self.amount.id): "100.00",
            str(self.note.id): "kept",
            str(self.code.id): "ABC",
        }
        retained = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            payload=stored,
            stored=stored,
        )
        self.assertEqual(retained[str(self.note.id)], "kept")
        with self.assertRaises(ValidationError) as hidden_unset:
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                payload={str(self.amount.id): "100.00", str(self.code.id): "ABC"},
                stored=stored,
            )
        self.assertIn("retained", str(hidden_unset.exception).lower())
        defaults = apply_create_defaults(
            organization=self.organization,
            entity=self.entity,
            schema_version=schema,
            payload={str(self.amount.id): "60000.00", str(self.code.id): "ABC"},
        )
        self.assertEqual(defaults[str(self.note.id)], "Finance review")
        low_defaults = apply_create_defaults(
            organization=self.organization,
            entity=self.entity,
            schema_version=schema,
            payload={str(self.amount.id): "100.00", str(self.code.id): "ABC"},
        )
        self.assertNotIn(str(self.note.id), low_defaults)
        self.note.validation = [
            {
                "kind": "defaultWhen",
                "condition": self._threshold(),
                "value": "x" * 201,
            }
        ]
        with self.assertRaises(ValidationError):
            self.note.full_clean()

    def test_invalid_rule_conditions_return_clear_validation_errors(self) -> None:
        self.note.validation = [
            {
                "kind": "requiredWhen",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "eq",
                        "left": {"fieldId": str(self.amount.id)},
                        "right": {"type": "integer", "value": 1},
                    },
                },
            }
        ]
        with self.assertRaises(ValidationError) as typed:
            self.note.full_clean()
        self.assertEqual(
            typed.exception.message_dict["validation"],
            ["Condition literals must match the field type."],
        )
        self.note.validation = [
            {
                "kind": "requiredWhen",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "regex",
                        "left": {"fieldId": str(self.note.id)},
                        "right": {"type": "text", "value": "Paper"},
                    },
                },
            }
        ]
        with self.assertRaises(ValidationError) as unknown_op:
            self.note.full_clean()
        self.assertEqual(
            unknown_op.exception.message_dict["validation"],
            ["Enter an allowlisted condition operator."],
        )

    def test_recursive_visibility_rules_are_rejected(self) -> None:
        self.amount.validation = [
            {
                "kind": "visibleWhen",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "eq",
                        "left": {"fieldId": str(self.note.id)},
                        "right": {"type": "text", "value": "show"},
                    },
                },
            }
        ]
        self.amount.save()
        self.note.validation = [
            {
                "kind": "defaultWhen",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "gt",
                        "left": {"fieldId": str(self.amount.id)},
                        "right": {"type": "currency", "value": "0.00"},
                    },
                },
                "value": "needed",
            }
        ]
        with self.assertRaises(ValidationError) as cycle:
            self.note.full_clean()
        self.assertEqual(
            cycle.exception.message_dict["validation"],
            ["Field rules cannot contain recursive references."],
        )
        self.note.validation = [
            {
                "kind": "requiredWhen",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "is_missing",
                        "left": {"fieldId": str(self.note.id)},
                    },
                },
            }
        ]
        self.note.full_clean()

    def test_stored_recursive_rules_fail_safely_on_write(self) -> None:
        amount_rules = [
            {
                "kind": "visibleWhen",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "eq",
                        "left": {"fieldId": str(self.note.id)},
                        "right": {"type": "text", "value": "show"},
                    },
                },
            }
        ]
        note_rules = [
            {
                "kind": "visibleWhen",
                "condition": {
                    "formatVersion": 1,
                    "expression": {
                        "op": "gt",
                        "left": {"fieldId": str(self.amount.id)},
                        "right": {"type": "currency", "value": "0.00"},
                    },
                },
            }
        ]
        EntityField.objects.filter(pk=self.amount.pk).update(validation=amount_rules)
        EntityField.objects.filter(pk=self.note.pk).update(validation=note_rules)
        with self.assertRaises(ValidationError) as cycle:
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                payload={
                    str(self.amount.id): "100.00",
                    str(self.note.id): "show",
                    str(self.code.id): "ABC",
                },
            )
        self.assertIn("recursive references", str(cycle.exception).lower())
