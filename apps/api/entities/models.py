from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Max

from applications.models import Application
from entities.field_schema import validate_field_schema
from tenancy.models import Organization
from tenancy.slugs import SLUG_MAX_LENGTH, normalize_slug


class Entity(models.Model):
    """Tenant-owned logical entity. IDs stay stable after archive."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="entities",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="entities",
    )
    name = models.CharField(max_length=120)
    alias = models.SlugField(max_length=SLUG_MAX_LENGTH)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    draft_revision = models.PositiveIntegerField(default=1)
    draft_form_selection = models.JSONField(default=dict, blank=True)
    active_version = models.ForeignKey(
        "EntityVersion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_for_entities",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="entities_entity_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "application", "id"],
                name="entities_entity_org_app_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["application", "alias"],
                name="entities_entity_app_alias_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "archived"]),
                name="entities_entity_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(draft_revision__gte=1),
                name="entities_entity_draft_revision_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="entities_entity_name_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(alias=""),
                name="entities_entity_alias_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.application_id}:{self.alias}"

    def clean(self) -> None:
        super().clean()
        self.name = self.name.strip()
        self.alias = normalize_slug(self.alias)
        if not self.name:
            raise ValidationError({"name": "Enter an entity name."})
        if self.application_id and self.application.organization_id != self.organization_id:
            raise ValidationError(
                {"application": "Application must belong to the same organization."}
            )
        if self.active_version_id:
            if self.active_version.organization_id != self.organization_id:
                raise ValidationError(
                    {"active_version": "Active version must belong to the same organization."}
                )
            if self.active_version.entity_id != self.id:
                raise ValidationError(
                    {"active_version": "Active version must belong to this entity."}
                )
        from forms.selection import parse_form_selection

        self.draft_form_selection = parse_form_selection(self.draft_form_selection)

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.name = self.name.strip()
        self.alias = normalize_slug(self.alias)
        from forms.selection import parse_form_selection

        self.draft_form_selection = parse_form_selection(self.draft_form_selection)
        super().save(*args, **kwargs)


class EntityVersion(models.Model):
    """Immutable published entity schema snapshot."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="entity_versions",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    sequence = models.PositiveIntegerField()
    schema = models.JSONField(default=dict, blank=True)
    checksum = models.CharField(max_length=128)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_entity_versions",
    )
    published_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="entities_version_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "entity", "id"],
                name="entities_version_org_entity_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["entity", "sequence"],
                name="entities_version_entity_sequence_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(sequence__gte=1),
                name="entities_version_sequence_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(checksum=""),
                name="entities_version_checksum_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.entity_id}:{self.sequence}"

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        if not self._state.adding:
            raise ValidationError({"id": "Published entity versions cannot be modified."})
        self.checksum = self.checksum.strip()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs) -> tuple[int, dict[str, int]]:  # type: ignore[no-untyped-def]
        raise ValidationError({"id": "Published entity versions cannot be deleted."})

    def clean(self) -> None:
        super().clean()
        self.checksum = self.checksum.strip()
        if not self.checksum:
            raise ValidationError({"checksum": "Enter a version checksum."})
        if not isinstance(self.schema, dict):
            raise ValidationError({"schema": "Schema must be an object."})
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to the same organization."})


FIELD_TYPES = (
    "text",
    "multiline",
    "email",
    "url",
    "phone",
    "integer",
    "decimal",
    "currency",
    "percentage",
    "date",
    "time",
    "datetime",
    "dropdown",
    "radio",
    "checkbox_group",
    "multi_select",
    "boolean",
    "user",
    "lookup",
    "attachment",
    "record_id",
    "created_at",
    "updated_at",
    "created_by",
    "updated_by",
    "auto_number",
    "workflow_status",
)


class EntityField(models.Model):
    """Stable field identity plus the draft metadata contract."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        DEPRECATED = "deprecated", "Deprecated"
        ARCHIVED = "archived", "Archived"

    class FieldType(models.TextChoices):
        TEXT = "text", "Text"
        MULTILINE = "multiline", "Multiline"
        EMAIL = "email", "Email"
        URL = "url", "URL"
        PHONE = "phone", "Phone"
        INTEGER = "integer", "Integer"
        DECIMAL = "decimal", "Decimal"
        CURRENCY = "currency", "Currency"
        PERCENTAGE = "percentage", "Percentage"
        DATE = "date", "Date"
        TIME = "time", "Time"
        DATETIME = "datetime", "Datetime"
        DROPDOWN = "dropdown", "Dropdown"
        RADIO = "radio", "Radio"
        CHECKBOX_GROUP = "checkbox_group", "Checkbox group"
        MULTI_SELECT = "multi_select", "Multi-select"
        BOOLEAN = "boolean", "Boolean"
        USER = "user", "User"
        LOOKUP = "lookup", "Lookup"
        ATTACHMENT = "attachment", "Attachment"
        RECORD_ID = "record_id", "Record ID"
        CREATED_AT = "created_at", "Created at"
        UPDATED_AT = "updated_at", "Updated at"
        CREATED_BY = "created_by", "Created by"
        UPDATED_BY = "updated_by", "Updated by"
        AUTO_NUMBER = "auto_number", "Auto-number"
        WORKFLOW_STATUS = "workflow_status", "Workflow status"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="entity_fields",
    )
    entity = models.ForeignKey(
        Entity,
        on_delete=models.CASCADE,
        related_name="fields",
    )
    alias = models.SlugField(max_length=SLUG_MAX_LENGTH)
    label = models.CharField(max_length=120, default="")
    description = models.TextField(blank=True, default="")
    field_type = models.CharField(
        max_length=32,
        choices=FieldType.choices,
        default=FieldType.TEXT,
    )
    required = models.BooleanField(default=False)
    unique = models.BooleanField(default=False)
    read_only = models.BooleanField(default=False)
    searchable = models.BooleanField(default=False)
    indexed = models.BooleanField(default=False)
    default_value = models.JSONField(null=True, blank=True)
    validation = models.JSONField(default=list, blank=True)
    configuration = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="entities_field_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["entity", "alias"],
                name="entities_field_entity_alias_uniq",
            ),
            models.UniqueConstraint(
                fields=["entity", "sort_order"],
                condition=models.Q(status__in=["active", "deprecated"]),
                name="entities_field_entity_order_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "deprecated", "archived"]),
                name="entities_field_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(field_type__in=list(FIELD_TYPES)),
                name="entities_field_type_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(alias=""),
                name="entities_field_alias_present",
            ),
            models.CheckConstraint(
                condition=~models.Q(label=""),
                name="entities_field_label_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.entity_id}:{self.alias}"

    def clean(self) -> None:
        super().clean()
        self.alias = normalize_slug(self.alias)
        self.label = self.label.strip()
        self.description = self.description.strip()
        if not self.label:
            raise ValidationError({"label": "Enter a field label."})
        if self.field_type not in FIELD_TYPES:
            raise ValidationError({"field_type": "Enter a supported field type."})
        if not isinstance(self.validation, list):
            raise ValidationError({"validation": "Validation must be a list."})
        if not isinstance(self.configuration, dict):
            raise ValidationError({"configuration": "Configuration must be an object."})
        if self.unique and self.field_type in {
            "multiline",
            "checkbox_group",
            "multi_select",
            "attachment",
        }:
            raise ValidationError({"unique": "This field type cannot be unique."})
        self.configuration = validate_field_schema(self)
        from entities.field_rules import assert_field_rule_graph, normalize_field_validation

        catalog = None
        siblings: list[EntityField] = []
        if self.entity_id:
            siblings = list(
                EntityField.objects.filter(entity_id=self.entity_id).exclude(
                    status=EntityField.Status.ARCHIVED
                )
            )
            catalog = [
                {
                    "id": str(item.id),
                    "type": item.field_type,
                    "configuration": item.configuration,
                }
                for item in siblings
            ]
            if all(item["id"] != str(self.id) for item in catalog):
                catalog.append(
                    {
                        "id": str(self.id),
                        "type": self.field_type,
                        "configuration": self.configuration,
                    }
                )
        self.validation = normalize_field_validation(self.validation, fields=catalog)
        if self.entity_id:
            rules_by_field = {str(item.id): item.validation for item in siblings}
            rules_by_field[str(self.id)] = self.validation
            assert_field_rule_graph(rules_by_field)
        original_default = self.default_value
        try:
            for rule in self.validation:
                if not isinstance(rule, dict) or rule.get("kind") != "defaultWhen":
                    continue
                self.default_value = rule.get("value")
                try:
                    self.configuration = validate_field_schema(self)
                except ValidationError as exc:
                    raise ValidationError(
                        {"validation": "defaultWhen values must match the field type."}
                    ) from exc
        finally:
            self.default_value = original_default
        self.configuration = validate_field_schema(self)
        if self.entity_id and self.entity.organization_id != self.organization_id:
            raise ValidationError({"entity": "Entity must belong to the same organization."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        if self._state.adding and self.entity_id:
            current = EntityField.objects.filter(entity_id=self.entity_id).exclude(
                status=EntityField.Status.ARCHIVED
            )
            if current.filter(sort_order=self.sort_order).exists():
                max_order = current.aggregate(max_order=Max("sort_order"))["max_order"]
                self.sort_order = 0 if max_order is None else max_order + 1
        self.alias = normalize_slug(self.alias)
        self.label = self.label.strip()
        self.description = self.description.strip()
        if not self._state.adding:
            previous = (
                EntityField.objects.filter(pk=self.pk).values_list("alias", "field_type").first()
            )
            if previous is not None:
                previous_alias, previous_type = previous
                if previous_alias != self.alias:
                    raise ValidationError({"alias": "Field aliases cannot change after create."})
                if previous_type != self.field_type:
                    raise ValidationError({"field_type": "Field types cannot change after create."})
        self.configuration = validate_field_schema(self)
        super().save(*args, **kwargs)


class EntityFieldOption(models.Model):
    """Stable choice option identity. Labels are display-only and IDs are never reused."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="entity_field_options",
    )
    field = models.ForeignKey(
        EntityField,
        on_delete=models.CASCADE,
        related_name="options",
    )
    label = models.CharField(max_length=120)
    sort_order = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "id"],
                name="entities_option_org_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["organization", "field", "id"],
                name="entities_option_org_field_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["field", "label"],
                name="entities_option_field_label_uniq",
            ),
            models.UniqueConstraint(
                fields=["field", "sort_order"],
                name="entities_option_field_order_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "archived"]),
                name="entities_option_status_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(label=""),
                name="entities_option_label_present",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.field_id}:{self.label}"

    def clean(self) -> None:
        super().clean()
        self.label = self.label.strip()
        if not self.label:
            raise ValidationError({"label": "Enter an option label."})
        if self.field_id and self.field.organization_id != self.organization_id:
            raise ValidationError({"field": "Field must belong to the same organization."})
        if self.field_id and self.field.field_type not in {
            "dropdown",
            "radio",
            "checkbox_group",
            "multi_select",
        }:
            raise ValidationError({"field": "Options belong only to choice fields."})

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        if not self._state.adding:
            previous = (
                EntityFieldOption.objects.filter(pk=self.pk)
                .values_list("field_id", flat=True)
                .first()
            )
            if previous is not None and previous != self.field_id:
                raise ValidationError({"field": "Option field identity cannot change."})
        elif self.field_id:
            current = EntityFieldOption.objects.filter(field_id=self.field_id)
            if current.filter(sort_order=self.sort_order).exists():
                max_order = current.aggregate(max_order=Max("sort_order"))["max_order"]
                self.sort_order = 0 if max_order is None else max_order + 1
        self.label = self.label.strip()
        self.full_clean()
        super().save(*args, **kwargs)
