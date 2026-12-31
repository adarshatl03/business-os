from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max

from applications.exceptions import DependencyExists, DraftRevisionConflict
from applications.models import Application
from audit.services import append_audit_event
from entities.choice_fields import is_choice_family
from entities.field_dependencies import scan_field_dependencies
from entities.models import FIELD_TYPES, Entity, EntityField, EntityFieldOption
from entities.services import _active_entity, _lock_application
from entities.system_fields import is_system_family
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from records.query_indexes import sync_field_query_indexes
from tenancy.exceptions import UniqueConflict
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization
from tenancy.slugs import SLUG_MAX_LENGTH, normalize_slug

_TEMP_ORDER_BASE = 1_000_000
_EDITABLE_STATUSES = (EntityField.Status.ACTIVE, EntityField.Status.DEPRECATED)


def _alias_from_label(label: str) -> str:
    raw = "".join(
        ch.lower() if ("a" <= ch.lower() <= "z" or "0" <= ch <= "9") else "-"
        for ch in label.strip()
    )
    collapsed = "-".join(part for part in raw.split("-") if part)
    truncated = collapsed[:SLUG_MAX_LENGTH].rstrip("-")
    return normalize_slug(truncated or "field")


def _editable_fields(*, organization: Organization, entity: Entity):
    return EntityField.objects.filter(
        organization=organization,
        entity=entity,
        status__in=_EDITABLE_STATUSES,
    )


def _archived_fields(*, organization: Organization, entity: Entity):
    return EntityField.objects.filter(
        organization=organization,
        entity=entity,
        status=EntityField.Status.ARCHIVED,
    )


def _get_field(
    *,
    organization: Organization,
    entity: Entity,
    field_id: UUID,
    for_update: bool = False,
    include_archived: bool = False,
) -> EntityField:
    queryset = EntityField.objects.filter(
        organization=organization,
        entity=entity,
        pk=field_id,
    )
    if not include_archived:
        queryset = queryset.filter(status__in=_EDITABLE_STATUSES)
    if for_update:
        queryset = queryset.select_for_update()
    field = queryset.first()
    if field is None:
        raise ValidationError({"field": "Field not found."})
    return field


def _reject_system_lifecycle(field: EntityField) -> None:
    if is_system_family(field.field_type):
        raise ValidationError({"status": "System fields cannot be deprecated or archived."})


def _compact_editable_field_orders(*, organization: Organization, entity: Entity) -> None:
    fields = list(
        _editable_fields(organization=organization, entity=entity)
        .select_for_update()
        .order_by("sort_order", "id")
    )
    for index, field in enumerate(fields):
        field.sort_order = _TEMP_ORDER_BASE + index
        field.save(update_fields=["sort_order", "updated_at"])
    for index, field in enumerate(fields):
        field.sort_order = index
        field.save(update_fields=["sort_order", "updated_at"])


def _resequence_options(*, organization: Organization, field: EntityField) -> None:
    options = list(
        EntityFieldOption.objects.select_for_update()
        .filter(organization=organization, field=field)
        .order_by("sort_order", "id")
    )
    for index, option in enumerate(options):
        option.sort_order = _TEMP_ORDER_BASE + index
        option.save(update_fields=["sort_order", "updated_at"])
    active = [option for option in options if option.status == EntityFieldOption.Status.ACTIVE]
    archived = [option for option in options if option.status == EntityFieldOption.Status.ARCHIVED]
    for index, option in enumerate([*active, *archived]):
        option.sort_order = index
        option.save(update_fields=["sort_order", "updated_at"])


def _require_choice_field(field: EntityField) -> None:
    if not is_choice_family(field.field_type):
        raise ValidationError({"field": "Options belong only to choice fields."})


def _bump_drafts(*, application: Application, entity: Entity) -> None:
    entity.draft_revision += 1
    entity.save(update_fields=["draft_revision", "updated_at"])
    application.draft_revision += 1
    application.save(update_fields=["draft_revision", "updated_at"])


def _system_defaults(field_type: str, *, read_only: bool, unique: bool) -> tuple[bool, bool]:
    if not is_system_family(field_type):
        return read_only, unique
    if field_type in {"record_id", "auto_number"}:
        return True, True
    return True, unique


def list_entity_fields(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
) -> tuple[Application, Entity, list[EntityField], list[EntityField]]:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    entity = _active_entity(
        organization=organization,
        application=application,
        entity_id=entity_id,
    )
    fields = list(
        _editable_fields(organization=organization, entity=entity).order_by("sort_order", "id")
    )
    archived = list(
        _archived_fields(organization=organization, entity=entity).order_by("alias", "id")
    )
    return application, entity, fields, archived


def get_entity_field(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
) -> tuple[Application, Entity, EntityField]:
    application, entity, _fields, _archived = list_entity_fields(
        organization=organization,
        application_id=application_id,
        entity_id=entity_id,
    )
    field = _get_field(
        organization=organization,
        entity=entity,
        field_id=field_id,
        include_archived=True,
    )
    return application, entity, field


def create_entity_field(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    expected_draft_revision: int,
    label: str,
    field_type: str,
    alias: str | None = None,
    description: str = "",
    required: bool = False,
    unique: bool = False,
    read_only: bool = False,
    searchable: bool = False,
    indexed: bool = False,
    default_value=None,
    validation=None,
    configuration=None,
) -> tuple[Application, Entity, EntityField]:
    require_organization_action(organization, "applications")
    if field_type == "attachment":
        raise ValidationError({"field_type": "Attachment fields wait on the file service."})
    if field_type not in FIELD_TYPES:
        raise ValidationError({"field_type": "Enter a supported field type."})
    resolved_alias = normalize_slug(alias) if alias else _alias_from_label(label)
    read_only, unique = _system_defaults(field_type, read_only=read_only, unique=unique)
    try:
        with transaction.atomic():
            application = _lock_application(
                organization=organization,
                application_id=application_id,
                expected_draft_revision=expected_draft_revision,
            )
            entity = _active_entity(
                organization=organization,
                application=application,
                entity_id=entity_id,
                for_update=True,
            )
            if EntityField.objects.filter(entity=entity, alias=resolved_alias).exists():
                raise UniqueConflict("A field with this alias already exists.")
            current = _editable_fields(organization=organization, entity=entity)
            max_order = current.aggregate(max_order=Max("sort_order"))["max_order"]
            field = EntityField(
                organization=organization,
                entity=entity,
                alias=resolved_alias,
                label=label,
                description=description,
                field_type=field_type,
                required=required,
                unique=unique,
                read_only=read_only,
                searchable=searchable,
                indexed=indexed,
                default_value=default_value,
                validation=[] if validation is None else validation,
                configuration={} if configuration is None else configuration,
                sort_order=0 if max_order is None else max_order + 1,
            )
            field.full_clean()
            field.save()
            sync_field_query_indexes(field)
            seed_default_field_permissions(organization=organization, field=field)
            _bump_drafts(application=application, entity=entity)
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="entity_field",
                target_id=field.id,
                event="application.entity.field.create",
                after={
                    "entityId": str(entity.id),
                    "alias": field.alias,
                    "fieldType": field.field_type,
                    "sortOrder": field.sort_order,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("A field with this alias already exists.") from exc
    except DraftRevisionConflict:
        raise
    return application, entity, field


def update_entity_field(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
    expected_draft_revision: int,
    updates: dict,
) -> tuple[Application, Entity, EntityField]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        entity = _active_entity(
            organization=organization,
            application=application,
            entity_id=entity_id,
            for_update=True,
        )
        field = _get_field(
            organization=organization,
            entity=entity,
            field_id=field_id,
            for_update=True,
        )
        before = {
            "label": field.label,
            "description": field.description,
            "required": field.required,
            "unique": field.unique,
            "readOnly": field.read_only,
            "searchable": field.searchable,
            "indexed": field.indexed,
            "defaultValue": field.default_value,
            "configuration": field.configuration,
            "status": field.status,
        }
        if "label" in updates:
            field.label = updates["label"]
        if "description" in updates:
            field.description = updates["description"]
        if "required" in updates:
            field.required = updates["required"]
        if "unique" in updates:
            field.unique = updates["unique"]
        if "read_only" in updates:
            field.read_only = updates["read_only"]
        if "searchable" in updates:
            field.searchable = updates["searchable"]
        if "indexed" in updates:
            field.indexed = updates["indexed"]
        if "default_value" in updates:
            field.default_value = updates["default_value"]
        if "validation" in updates:
            field.validation = updates["validation"]
        if "configuration" in updates:
            field.configuration = updates["configuration"]
        if "status" in updates:
            _reject_system_lifecycle(field)
            field.status = updates["status"]
        field.read_only, field.unique = _system_defaults(
            field.field_type,
            read_only=field.read_only,
            unique=field.unique,
        )
        field.full_clean()
        field.save()
        sync_field_query_indexes(field)
        _bump_drafts(application=application, entity=entity)
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity_field",
            target_id=field.id,
            event="application.entity.field.update",
            before=before,
            after={
                "label": field.label,
                "description": field.description,
                "required": field.required,
                "unique": field.unique,
                "readOnly": field.read_only,
                "searchable": field.searchable,
                "indexed": field.indexed,
                "defaultValue": field.default_value,
                "configuration": field.configuration,
                "status": field.status,
                "draftRevision": application.draft_revision,
            },
        )
    return application, entity, field


def reorder_entity_fields(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    expected_draft_revision: int,
    field_ids: list[UUID],
) -> tuple[Application, Entity, list[EntityField]]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        entity = _active_entity(
            organization=organization,
            application=application,
            entity_id=entity_id,
            for_update=True,
        )
        fields = list(
            _editable_fields(organization=organization, entity=entity)
            .select_for_update()
            .order_by("sort_order", "id")
        )
        current_ids = {field.id for field in fields}
        if len(field_ids) != len(current_ids) or set(field_ids) != current_ids:
            raise ValidationError(
                {"fieldIds": "Provide every field exactly once in the new order."}
            )
        by_id = {field.id: field for field in fields}
        for index, field in enumerate(fields):
            field.sort_order = _TEMP_ORDER_BASE + index
            field.save(update_fields=["sort_order", "updated_at"])
        for index, field_id in enumerate(field_ids):
            field = by_id[field_id]
            field.sort_order = index
            field.save(update_fields=["sort_order", "updated_at"])
        _bump_drafts(application=application, entity=entity)
        ordered = [by_id[field_id] for field_id in field_ids]
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity",
            target_id=entity.id,
            event="application.entity.field.reorder",
            after={
                "fieldIds": [str(field_id) for field_id in field_ids],
                "draftRevision": application.draft_revision,
            },
        )
    return application, entity, ordered


def archive_entity_field(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
    expected_draft_revision: int,
) -> tuple[Application, Entity, EntityField]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        entity = _active_entity(
            organization=organization,
            application=application,
            entity_id=entity_id,
            for_update=True,
        )
        field = _get_field(
            organization=organization,
            entity=entity,
            field_id=field_id,
            for_update=True,
        )
        _reject_system_lifecycle(field)
        dependencies = scan_field_dependencies(
            organization=organization,
            entity=entity,
            field=field,
        )
        if not dependencies["canArchive"]:
            raise DependencyExists("Remove dependent configuration before archiving this field.")
        before = {"status": field.status, "alias": field.alias}
        field.status = EntityField.Status.ARCHIVED
        field.full_clean()
        field.save()
        sync_field_query_indexes(field)
        _compact_editable_field_orders(organization=organization, entity=entity)
        _bump_drafts(application=application, entity=entity)
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity_field",
            target_id=field.id,
            event="application.entity.field.archive",
            before=before,
            after={
                "status": field.status,
                "alias": field.alias,
                "draftRevision": application.draft_revision,
            },
        )
    return application, entity, field


def list_field_options(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
) -> tuple[Application, Entity, EntityField, list[EntityFieldOption]]:
    application, entity, field = get_entity_field(
        organization=organization,
        application_id=application_id,
        entity_id=entity_id,
        field_id=field_id,
    )
    _require_choice_field(field)
    options = list(
        EntityFieldOption.objects.filter(
            organization=organization,
            field=field,
        ).order_by("status", "sort_order", "id")
    )
    active = [option for option in options if option.status == EntityFieldOption.Status.ACTIVE]
    archived = [option for option in options if option.status == EntityFieldOption.Status.ARCHIVED]
    return application, entity, field, [*active, *archived]


def create_field_option(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
    expected_draft_revision: int,
    label: str,
) -> tuple[Application, Entity, EntityField, EntityFieldOption]:
    require_organization_action(organization, "applications")
    try:
        with transaction.atomic():
            application = _lock_application(
                organization=organization,
                application_id=application_id,
                expected_draft_revision=expected_draft_revision,
            )
            entity = _active_entity(
                organization=organization,
                application=application,
                entity_id=entity_id,
                for_update=True,
            )
            field = _get_field(
                organization=organization,
                entity=entity,
                field_id=field_id,
                for_update=True,
            )
            _require_choice_field(field)
            if EntityFieldOption.objects.filter(field=field, label=label.strip()).exists():
                raise UniqueConflict("An option with this label already exists.")
            max_order = EntityFieldOption.objects.filter(field=field).aggregate(
                max_order=Max("sort_order")
            )["max_order"]
            option = EntityFieldOption(
                organization=organization,
                field=field,
                label=label,
                sort_order=0 if max_order is None else max_order + 1,
            )
            option.full_clean()
            option.save()
            _bump_drafts(application=application, entity=entity)
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="entity_field_option",
                target_id=option.id,
                event="application.entity.field.option.create",
                after={
                    "fieldId": str(field.id),
                    "label": option.label,
                    "sortOrder": option.sort_order,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("An option with this label already exists.") from exc
    return application, entity, field, option


def update_field_option(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
    option_id: UUID,
    expected_draft_revision: int,
    label: str,
) -> tuple[Application, Entity, EntityField, EntityFieldOption]:
    require_organization_action(organization, "applications")
    try:
        with transaction.atomic():
            application = _lock_application(
                organization=organization,
                application_id=application_id,
                expected_draft_revision=expected_draft_revision,
            )
            entity = _active_entity(
                organization=organization,
                application=application,
                entity_id=entity_id,
                for_update=True,
            )
            field = _get_field(
                organization=organization,
                entity=entity,
                field_id=field_id,
                for_update=True,
            )
            _require_choice_field(field)
            option = (
                EntityFieldOption.objects.select_for_update()
                .filter(
                    organization=organization,
                    field=field,
                    pk=option_id,
                    status=EntityFieldOption.Status.ACTIVE,
                )
                .first()
            )
            if option is None:
                raise ValidationError({"option": "Option not found."})
            if (
                EntityFieldOption.objects.filter(field=field, label=label.strip())
                .exclude(pk=option.id)
                .exists()
            ):
                raise UniqueConflict("An option with this label already exists.")
            before = {"label": option.label}
            option.label = label
            option.full_clean()
            option.save()
            _bump_drafts(application=application, entity=entity)
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="entity_field_option",
                target_id=option.id,
                event="application.entity.field.option.update",
                before=before,
                after={
                    "label": option.label,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("An option with this label already exists.") from exc
    return application, entity, field, option


def reorder_field_options(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
    expected_draft_revision: int,
    option_ids: list[UUID],
) -> tuple[Application, Entity, EntityField, list[EntityFieldOption]]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        entity = _active_entity(
            organization=organization,
            application=application,
            entity_id=entity_id,
            for_update=True,
        )
        field = _get_field(
            organization=organization,
            entity=entity,
            field_id=field_id,
            for_update=True,
        )
        _require_choice_field(field)
        options = list(
            EntityFieldOption.objects.select_for_update()
            .filter(
                organization=organization,
                field=field,
                status=EntityFieldOption.Status.ACTIVE,
            )
            .order_by("sort_order", "id")
        )
        current_ids = {option.id for option in options}
        if len(option_ids) != len(current_ids) or set(option_ids) != current_ids:
            raise ValidationError(
                {"optionIds": "Provide every active option exactly once in the new order."}
            )
        by_id = {option.id: option for option in options}
        _resequence_options(organization=organization, field=field)
        for index, option_id in enumerate(option_ids):
            option = by_id[option_id]
            option.sort_order = _TEMP_ORDER_BASE + 500_000 + index
            option.save(update_fields=["sort_order", "updated_at"])
        archived = list(
            EntityFieldOption.objects.select_for_update()
            .filter(
                organization=organization,
                field=field,
                status=EntityFieldOption.Status.ARCHIVED,
            )
            .order_by("sort_order", "id")
        )
        for index, option in enumerate(archived):
            option.sort_order = _TEMP_ORDER_BASE + 600_000 + index
            option.save(update_fields=["sort_order", "updated_at"])
        for index, option_id in enumerate(option_ids):
            option = by_id[option_id]
            option.sort_order = index
            option.save(update_fields=["sort_order", "updated_at"])
        for index, option in enumerate(archived):
            option.sort_order = len(option_ids) + index
            option.save(update_fields=["sort_order", "updated_at"])
        _bump_drafts(application=application, entity=entity)
        ordered = [by_id[option_id] for option_id in option_ids]
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity_field",
            target_id=field.id,
            event="application.entity.field.option.reorder",
            after={
                "optionIds": [str(option_id) for option_id in option_ids],
                "draftRevision": application.draft_revision,
            },
        )
    return application, entity, field, ordered


def archive_field_option(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    field_id: UUID,
    option_id: UUID,
    expected_draft_revision: int,
) -> tuple[Application, Entity, EntityField, EntityFieldOption]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        entity = _active_entity(
            organization=organization,
            application=application,
            entity_id=entity_id,
            for_update=True,
        )
        field = _get_field(
            organization=organization,
            entity=entity,
            field_id=field_id,
            for_update=True,
        )
        _require_choice_field(field)
        option = (
            EntityFieldOption.objects.select_for_update()
            .filter(
                organization=organization,
                field=field,
                pk=option_id,
                status=EntityFieldOption.Status.ACTIVE,
            )
            .first()
        )
        if option is None:
            raise ValidationError({"option": "Option not found."})
        before = {"label": option.label, "status": option.status}
        option.status = EntityFieldOption.Status.ARCHIVED
        option.full_clean()
        option.save()
        _resequence_options(organization=organization, field=field)
        _bump_drafts(application=application, entity=entity)
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity_field_option",
            target_id=option.id,
            event="application.entity.field.option.archive",
            before=before,
            after={
                "label": option.label,
                "status": option.status,
                "draftRevision": application.draft_revision,
            },
        )
    option.refresh_from_db()
    return application, entity, field, option
