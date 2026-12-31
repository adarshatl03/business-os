from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField
from expressions.condition_validate import (
    SAFE_FIELD_ERROR,
    evaluate_authorized_condition,
    validate_condition_document,
)
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class ConditionValidateTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("condition-owner@example.com")
        self.employee = _activate_user("condition-employee@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Condition Org",
            slug="condition-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.employee.email,
            role=Membership.Role.MEMBER,
        )
        self.membership = accept_invitation(
            actor=self.employee,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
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
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.title)
        seed_default_field_permissions(organization=self.organization, field=self.salary)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.salary.id,
        ).update(access=FieldPermission.Access.HIDDEN)

        other_owner = _activate_user("condition-tenant-b@example.com")
        self.other_org = provision_organization(
            actor=other_owner,
            name="Condition Other",
            slug="condition-other",
        )
        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_application = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        self.other_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_application,
            name="Request",
            alias="request",
        )
        self.other_title = EntityField.objects.create(
            organization=self.other_org,
            entity=self.other_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        bind_tenant(self.organization)

    def _document(self, field_id: str, value: str = "Paper") -> dict:
        return {
            "formatVersion": 1,
            "expression": {
                "op": "eq",
                "left": {"fieldId": field_id},
                "right": {"type": "text", "value": value},
            },
        }

    def test_readable_field_condition_is_accepted(self) -> None:
        parsed = validate_condition_document(
            self._document(str(self.title.id)),
            organization=self.organization,
            membership=self.membership,
            entity=self.entity,
        )
        self.assertEqual(parsed["expression"]["left"]["fieldId"], str(self.title.id))

    def test_hidden_unknown_archived_and_foreign_fields_are_rejected_safely(self) -> None:
        with self.assertRaises(ValidationError) as hidden:
            validate_condition_document(
                self._document(str(self.salary.id), "secret"),
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertEqual(hidden.exception.message_dict["expression"], [SAFE_FIELD_ERROR])
        self.assertNotIn(str(self.salary.id), str(hidden.exception))

        with self.assertRaises(ValidationError) as unknown:
            validate_condition_document(
                self._document("15151515-1515-4151-8151-151515151515"),
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertNotIn("15151515-1515-4151-8151-151515151515", str(unknown.exception))

        self.title.status = EntityField.Status.ARCHIVED
        self.title.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            validate_condition_document(
                self._document(str(self.title.id)),
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )

        with self.assertRaises(ValidationError) as foreign:
            validate_condition_document(
                self._document(str(self.other_title.id)),
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertNotIn(str(self.other_title.id), str(foreign.exception))

    def test_type_mismatch_depth_and_legacy_shape_are_rejected(self) -> None:
        with self.assertRaises(ValidationError) as typed:
            validate_condition_document(
                {
                    "formatVersion": 1,
                    "expression": {
                        "op": "eq",
                        "left": {"fieldId": str(self.title.id)},
                        "right": {"type": "integer", "value": 1},
                    },
                },
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertEqual(
            typed.exception.message_dict["expression"],
            ["Condition literals must match the field type."],
        )
        nested: dict = {
            "op": "eq",
            "left": {"fieldId": str(self.title.id)},
            "right": {"type": "text", "value": "Paper"},
        }
        for _ in range(10):
            nested = {"op": "not", "args": [nested]}
        with self.assertRaises(ValidationError) as depth:
            validate_condition_document(
                {"formatVersion": 1, "expression": nested},
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertEqual(
            depth.exception.message_dict["expression"],
            ["Condition nesting exceeds the maximum depth."],
        )
        with self.assertRaises(ValidationError):
            validate_condition_document(
                {
                    "formatVersion": 1,
                    "expression": {
                        "operator": "and",
                        "conditions": [{"fieldId": str(self.title.id), "value": "Paper"}],
                    },
                },
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )

    def test_unknown_operator_node_cap_and_in_list_cap_have_clear_errors(self) -> None:
        with self.assertRaises(ValidationError) as unknown_op:
            validate_condition_document(
                {
                    "formatVersion": 1,
                    "expression": {
                        "op": "regex",
                        "left": {"fieldId": str(self.title.id)},
                        "right": {"type": "text", "value": "Paper"},
                    },
                },
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertEqual(
            unknown_op.exception.message_dict["expression"],
            ["Enter an allowlisted condition operator."],
        )
        wide = {
            "op": "or",
            "args": [
                {
                    "op": "eq",
                    "left": {"fieldId": str(self.title.id)},
                    "right": {"type": "text", "value": f"Paper {index}"},
                }
                for index in range(100)
            ],
        }
        with self.assertRaises(ValidationError) as nodes:
            validate_condition_document(
                {"formatVersion": 1, "expression": wide},
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertEqual(
            nodes.exception.message_dict["expression"],
            ["Condition exceeds the maximum node count."],
        )
        with self.assertRaises(ValidationError) as in_list:
            validate_condition_document(
                {
                    "formatVersion": 1,
                    "expression": {
                        "op": "in",
                        "left": {"fieldId": str(self.title.id)},
                        "right": {
                            "type": "text",
                            "value": [f"value-{index}" for index in range(51)],
                        },
                    },
                },
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
            )
        self.assertEqual(
            in_list.exception.message_dict["expression"],
            ["in lists accept at most 50 values."],
        )

    def test_authorized_evaluation_uses_masked_payload_and_rejects_code(self) -> None:
        payload = {str(self.title.id): "Paper", str(self.salary.id): "secret"}
        self.assertTrue(
            evaluate_authorized_condition(
                self._document(str(self.title.id)),
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
                payload=payload,
            )
        )
        self.assertFalse(
            evaluate_authorized_condition(
                self._document(str(self.title.id), "Ink"),
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
                payload=payload,
            )
        )
        with self.assertRaises(ValidationError) as hidden:
            evaluate_authorized_condition(
                self._document(str(self.salary.id), "secret"),
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
                payload=payload,
            )
        self.assertNotIn(str(self.salary.id), str(hidden.exception))
        with self.assertRaises(ValidationError):
            evaluate_authorized_condition(
                {"formatVersion": 1, "expression": "payload.title == 'Paper'"},
                organization=self.organization,
                membership=self.membership,
                entity=self.entity,
                payload=payload,
            )
