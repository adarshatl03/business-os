from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from records.models import EntityRecord
from records.query_compile import compile_record_query
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class QueryCompileTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("query-compile-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Compile Org",
            slug="query-compile-org",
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
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:query-compile-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            configuration={
                "currency": "INR",
                "precision": 18,
                "scale": 2,
                "minValue": "0.00",
            },
        )
        self.fields = [
            {
                "id": str(self.title.id),
                "type": "text",
                "configuration": self.title.configuration,
            },
            {
                "id": str(self.amount.id),
                "type": "currency",
                "configuration": self.amount.configuration,
            },
        ]
        self.paper = self._record({str(self.title.id): "Paper", str(self.amount.id): "20.00"})
        self.ink = self._record({str(self.title.id): "Ink", str(self.amount.id): "5.00"})
        self.null_title = self._record({str(self.title.id): None, str(self.amount.id): "9.00"})
        self.missing_title = self._record({str(self.amount.id): "11.00"})

    def _record(self, data: dict) -> EntityRecord:
        return EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data=data,
            created_by=self.owner,
            updated_by=self.owner,
        )

    def _ids(self, request: dict) -> list:
        queryset, _canonical = compile_record_query(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True),
            request,
            fields=self.fields,
        )
        return list(queryset.values_list("id", flat=True))

    def test_compiles_nested_and_or_and_typed_comparisons(self) -> None:
        matched = self._ids(
            {
                "filter": {
                    "op": "and",
                    "args": [
                        {
                            "op": "or",
                            "args": [
                                {
                                    "op": "eq",
                                    "left": {"fieldId": str(self.title.id)},
                                    "right": {"type": "text", "value": "Paper"},
                                },
                                {
                                    "op": "eq",
                                    "left": {"fieldId": str(self.title.id)},
                                    "right": {"type": "text", "value": "Ink"},
                                },
                            ],
                        },
                        {
                            "op": "gte",
                            "left": {"fieldId": str(self.amount.id)},
                            "right": {"type": "currency", "value": "10.00"},
                        },
                    ],
                }
            }
        )
        self.assertEqual(matched, [self.paper.id])

    def test_null_and_missing_use_explicit_operators(self) -> None:
        self.assertEqual(
            self._ids(
                {
                    "filter": {
                        "op": "eq",
                        "left": {"fieldId": str(self.title.id)},
                        "right": {"type": "text", "value": "Paper"},
                    }
                }
            ),
            [self.paper.id],
        )
        self.assertEqual(
            set(
                self._ids(
                    {
                        "filter": {
                            "op": "is_null",
                            "left": {"fieldId": str(self.title.id)},
                        }
                    }
                )
            ),
            {self.null_title.id},
        )
        self.assertEqual(
            set(
                self._ids(
                    {
                        "filter": {
                            "op": "is_missing",
                            "left": {"fieldId": str(self.title.id)},
                        }
                    }
                )
            ),
            {self.missing_title.id},
        )

    def test_customer_text_is_parameterized_and_not_interpolated(self) -> None:
        payload = "Paper'; DROP TABLE records_entityrecord; --"
        queryset, _canonical = compile_record_query(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True),
            {
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": str(self.title.id)},
                    "right": {"type": "text", "value": payload},
                }
            },
            fields=self.fields,
        )
        sql, params = queryset.query.sql_with_params()
        self.assertNotIn(payload, sql)
        self.assertEqual(params[-1].obj, payload)
        self.assertEqual(list(queryset), [])
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 4)

    def test_sort_uses_extracted_values_with_nulls_last(self) -> None:
        ordered = self._ids(
            {
                "sort": [{"fieldId": str(self.amount.id), "direction": "desc"}],
            }
        )
        self.assertEqual(
            ordered,
            [self.paper.id, self.missing_title.id, self.null_title.id, self.ink.id],
        )
        queryset, _canonical = compile_record_query(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True),
            {"sort": [{"fieldId": str(self.amount.id), "direction": "desc"}]},
            fields=self.fields,
        )
        self.assertEqual(list(queryset.values_list("id", flat=True))[-1], self.ink.id)
