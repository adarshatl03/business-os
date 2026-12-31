from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from applications.models import Application
from audit.services import append_audit_event
from entities.models import Entity, EntityField, EntityVersion
from entities.system_fields import is_system_family
from identity.models import User
from policy.field_masks import reject_unwritable_keys
from policy.resolution import GrantDecision
from records.access import queryset_for_record_scope
from records.exceptions import IdempotencyKeyReused, RecordVersionConflict, SchemaVersionConflict
from records.historic import retain_historical_values
from records.idempotency import RECORD_CREATE, lookup_receipt, store_receipt
from records.links import restrict_referenced_record_delete, sync_record_links
from records.models import EntityRecord, RecordRevision
from records.revisions import append_record_revision, list_record_history, previous_revision_state
from records.sequences import allocate_auto_numbers
from records.unique import release_record_unique_values, sync_record_unique_values
from records.validation import load_record_definitions, validate_record_write
from records.writes import apply_create_defaults, assign_system_fields, merge_record_patch
from tenancy.models import Membership, Organization

LIST_LIMIT = 100


def _active_entity(*, organization: Organization, entity_id: UUID) -> Entity:
    entity = (
        Entity.objects.select_related("application")
        .filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        )
        .first()
    )
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    return entity


def _lock_application_and_entity_for_write(
    *,
    organization: Organization,
    entity_id: UUID,
) -> Entity:
    entity = (
        Entity.objects.filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        )
        .only("id", "application_id")
        .first()
    )
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    application = (
        Application.objects.select_for_update()
        .filter(organization=organization, pk=entity.application_id)
        .first()
    )
    if application is None:
        raise ValidationError({"entity": "Entity not found."})
    locked = (
        Entity.objects.select_for_update()
        .select_related("application")
        .filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        )
        .first()
    )
    if locked is None:
        raise ValidationError({"entity": "Entity not found."})
    return locked


def _require_writable_application(entity: Entity) -> None:
    if entity.application.status in {
        Application.Status.UNPUBLISHED,
        Application.Status.ARCHIVED,
    }:
        raise ValidationError(
            {"non_field_errors": "This application is not accepting record writes."}
        )


def _schema_version(
    *,
    organization: Organization,
    entity: Entity,
    schema_version_id: UUID,
) -> EntityVersion:
    schema_version = EntityVersion.objects.filter(
        organization=organization,
        entity=entity,
        pk=schema_version_id,
    ).first()
    if schema_version is None:
        raise ValidationError({"schemaVersionId": "Schema version not found."})
    if entity.active_version_id and entity.active_version_id != schema_version.id:
        raise SchemaVersionConflict()
    return schema_version


def _active_records(*, organization: Organization, entity: Entity | None = None):
    queryset = EntityRecord.objects.filter(
        organization=organization,
        deleted_at__isnull=True,
    )
    if entity is not None:
        queryset = queryset.filter(entity=entity)
    return queryset.select_related("entity", "schema_version")


def list_entity_records(
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
    entity_id: UUID,
) -> tuple[Entity, list[EntityRecord]]:
    entity = _active_entity(organization=organization, entity_id=entity_id)
    records = list(
        queryset_for_record_scope(
            _active_records(organization=organization, entity=entity),
            organization=organization,
            actor=actor,
            decision=decision,
        ).order_by("created_at", "id")[:LIST_LIMIT]
    )
    return entity, records


def list_deleted_entity_records(
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
    entity_id: UUID,
) -> tuple[Entity, list[EntityRecord]]:
    entity = _active_entity(organization=organization, entity_id=entity_id)
    records = list(
        queryset_for_record_scope(
            EntityRecord.objects.filter(
                organization=organization,
                entity=entity,
                deleted_at__isnull=False,
            ).select_related("entity", "schema_version"),
            organization=organization,
            actor=actor,
            decision=decision,
        ).order_by("-deleted_at", "id")[:LIST_LIMIT]
    )
    return entity, records


def get_entity_record(
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
    record_id: UUID,
) -> EntityRecord:
    record = (
        queryset_for_record_scope(
            _active_records(organization=organization),
            organization=organization,
            actor=actor,
            decision=decision,
        )
        .filter(pk=record_id)
        .first()
    )
    if record is None:
        raise ValidationError({"record": "Record not found."})
    return record


def get_record_history(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    record_id: UUID,
) -> tuple[EntityRecord, list[dict[str, Any]]]:
    record = (
        queryset_for_record_scope(
            EntityRecord.objects.filter(organization=organization),
            organization=organization,
            actor=actor,
            decision=decision,
        )
        .filter(pk=record_id)
        .first()
    )
    if record is None:
        raise ValidationError({"record": "Record not found."})
    return record, list_record_history(
        organization=organization,
        record=record,
        membership=membership,
    )


def create_entity_record(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    entity_id: UUID,
    schema_version_id: UUID,
    data: Any,
    decision: GrantDecision,
    idempotency_key: str,
    request_hash: str,
) -> EntityRecord:
    last_error: IntegrityError | None = None
    for attempt in range(2):
        try:
            with transaction.atomic():
                return _create_entity_record_once(
                    organization=organization,
                    actor=actor,
                    membership=membership,
                    entity_id=entity_id,
                    schema_version_id=schema_version_id,
                    data=data,
                    decision=decision,
                    idempotency_key=idempotency_key,
                    request_hash=request_hash,
                )
        except IntegrityError as exc:
            last_error = exc
            if attempt == 1:
                raise
    if last_error is not None:
        raise last_error
    raise RuntimeError("Record create did not complete.")


def _replay_created_record(
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
    receipt_hash: str,
    request_hash: str,
    resource_id: UUID,
) -> EntityRecord:
    if receipt_hash != request_hash:
        raise IdempotencyKeyReused()
    replayed = queryset_for_record_scope(
        EntityRecord.objects.filter(
            organization=organization,
            pk=resource_id,
            deleted_at__isnull=True,
        ),
        organization=organization,
        actor=actor,
        decision=decision,
    ).first()
    if replayed is None:
        raise ValidationError({"record": "Record not found."})
    return replayed


def _create_entity_record_once(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    entity_id: UUID,
    schema_version_id: UUID,
    data: Any,
    decision: GrantDecision,
    idempotency_key: str,
    request_hash: str,
) -> EntityRecord:
    receipt = lookup_receipt(
        organization=organization,
        actor=actor,
        operation=RECORD_CREATE,
        key=idempotency_key,
    )
    if receipt is not None:
        return _replay_created_record(
            organization=organization,
            actor=actor,
            decision=decision,
            receipt_hash=receipt.request_hash,
            request_hash=request_hash,
            resource_id=receipt.resource_id,
        )
    entity = _lock_application_and_entity_for_write(
        organization=organization,
        entity_id=entity_id,
    )
    _require_writable_application(entity)
    schema_version = _schema_version(
        organization=organization,
        entity=entity,
        schema_version_id=schema_version_id,
    )
    reject_unwritable_keys(membership=membership, payload=data, container="data")
    payload = apply_create_defaults(
        organization=organization,
        entity=entity,
        schema_version=schema_version,
        payload=data,
    )
    canonical = validate_record_write(
        organization=organization,
        entity=entity,
        schema_version=schema_version,
        payload=payload,
    )
    record_id = uuid4()
    try:
        store_receipt(
            organization=organization,
            actor=actor,
            operation=RECORD_CREATE,
            key=idempotency_key,
            request_hash=request_hash,
            resource_id=record_id,
        )
    except ValidationError:
        existing = lookup_receipt(
            organization=organization,
            actor=actor,
            operation=RECORD_CREATE,
            key=idempotency_key,
        )
        if existing is None:
            raise
        return _replay_created_record(
            organization=organization,
            actor=actor,
            decision=decision,
            receipt_hash=existing.request_hash,
            request_hash=request_hash,
            resource_id=existing.resource_id,
        )
    record = EntityRecord(
        id=record_id,
        organization=organization,
        entity=entity,
        schema_version=schema_version,
        data=canonical,
        record_version=1,
        created_by=actor,
        updated_by=actor,
    )
    record.save()
    definitions = load_record_definitions(
        organization=organization,
        entity=entity,
        schema_version=schema_version,
    )
    allocated = allocate_auto_numbers(
        organization=organization,
        record=record,
        schema_version=schema_version,
    )
    record.data = assign_system_fields(
        payload={**canonical, **allocated},
        record=record,
        actor=actor,
        definitions=definitions,
        creating=True,
    )
    record.save()
    sync_record_links(
        organization=organization,
        record=record,
        schema_version=schema_version,
        payload=record.data if isinstance(record.data, dict) else {},
    )
    sync_record_unique_values(
        organization=organization,
        record=record,
        schema_version=schema_version,
        payload=record.data if isinstance(record.data, dict) else {},
    )
    revision_id = uuid4()
    audit_event = append_audit_event(
        organization=organization,
        actor=actor,
        target_type="entity_record",
        target_id=record.id,
        event="record.create",
        after={
            "entityId": str(entity.id),
            "schemaVersionId": str(schema_version.id),
            "recordVersion": record.record_version,
            "revisionId": str(revision_id),
            "fieldIds": sorted(record.data),
        },
    )
    append_record_revision(
        organization=organization,
        record=record,
        actor=actor,
        event=RecordRevision.Event.CREATE,
        audit_event=audit_event,
        previous_snapshot={},
        previous_deleted=False,
        revision_id=revision_id,
    )
    return record


def update_entity_record(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    decision: GrantDecision,
    record_id: UUID,
    schema_version_id: UUID,
    expected_record_version: int,
    changes: Any,
    unset_field_ids: list[Any] | None = None,
) -> EntityRecord:
    with transaction.atomic():
        located = (
            queryset_for_record_scope(
                EntityRecord.objects.filter(
                    organization=organization,
                    deleted_at__isnull=True,
                ),
                organization=organization,
                actor=actor,
                decision=decision,
            )
            .filter(pk=record_id)
            .first()
        )
        if located is None:
            raise ValidationError({"record": "Record not found."})
        _lock_application_and_entity_for_write(
            organization=organization,
            entity_id=located.entity_id,
        )
        record = (
            queryset_for_record_scope(
                EntityRecord.objects.select_for_update().filter(
                    organization=organization,
                    deleted_at__isnull=True,
                ),
                organization=organization,
                actor=actor,
                decision=decision,
            )
            .filter(pk=record_id)
            .first()
        )
        if record is None:
            raise ValidationError({"record": "Record not found."})
        if record.record_version != expected_record_version:
            raise RecordVersionConflict()
        _require_writable_application(record.entity)
        reject_unwritable_keys(membership=membership, payload=changes, container="changes")
        reject_unwritable_keys(
            membership=membership,
            payload=unset_field_ids,
            container="unsetFieldIds",
        )
        schema_version = _schema_version(
            organization=organization,
            entity=record.entity,
            schema_version_id=schema_version_id,
        )
        definitions = load_record_definitions(
            organization=organization,
            entity=record.entity,
            schema_version=schema_version,
        )
        merged = merge_record_patch(
            stored=record.data if isinstance(record.data, dict) else {},
            changes=changes,
            unset_field_ids=unset_field_ids,
            definitions=definitions,
        )
        canonical = validate_record_write(
            organization=organization,
            entity=record.entity,
            schema_version=schema_version,
            payload=merged,
            stored=record.data if isinstance(record.data, dict) else {},
        )
        stored = record.data if isinstance(record.data, dict) else {}
        previous_snapshot, previous_deleted = previous_revision_state(
            organization=organization,
            record=record,
        )
        before = {
            "recordVersion": record.record_version,
            "fieldIds": sorted(stored),
        }
        retained = retain_historical_values(
            stored=stored,
            canonical=canonical,
            definitions=definitions,
        )
        record.data = retained
        record.schema_version = schema_version
        record.record_version = record.record_version + 1
        record.updated_by = actor
        record.save()
        record.data = assign_system_fields(
            payload=retained,
            record=record,
            actor=actor,
            definitions=definitions,
            creating=False,
            stored=stored,
        )
        record.save()
        sync_record_links(
            organization=organization,
            record=record,
            schema_version=schema_version,
            payload=record.data if isinstance(record.data, dict) else {},
        )
        sync_record_unique_values(
            organization=organization,
            record=record,
            schema_version=schema_version,
            payload=record.data if isinstance(record.data, dict) else {},
        )
        revision_id = uuid4()
        audit_event = append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity_record",
            target_id=record.id,
            event="record.update",
            before={**before, "revisionId": str(revision_id)},
            after={
                "entityId": str(record.entity_id),
                "schemaVersionId": str(record.schema_version_id),
                "recordVersion": record.record_version,
                "revisionId": str(revision_id),
                "fieldIds": sorted(record.data),
            },
        )
        append_record_revision(
            organization=organization,
            record=record,
            actor=actor,
            event=RecordRevision.Event.UPDATE,
            audit_event=audit_event,
            previous_snapshot=previous_snapshot,
            previous_deleted=previous_deleted,
            revision_id=revision_id,
        )
        return record


def delete_entity_record(
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
    record_id: UUID,
    expected_record_version: int,
) -> EntityRecord:
    with transaction.atomic():
        located = (
            queryset_for_record_scope(
                EntityRecord.objects.filter(
                    organization=organization,
                    deleted_at__isnull=True,
                ),
                organization=organization,
                actor=actor,
                decision=decision,
            )
            .filter(pk=record_id)
            .first()
        )
        if located is None:
            raise ValidationError({"record": "Record not found."})
        _lock_application_and_entity_for_write(
            organization=organization,
            entity_id=located.entity_id,
        )
        record = (
            queryset_for_record_scope(
                EntityRecord.objects.select_for_update().filter(
                    organization=organization,
                    deleted_at__isnull=True,
                ),
                organization=organization,
                actor=actor,
                decision=decision,
            )
            .filter(pk=record_id)
            .first()
        )
        if record is None:
            raise ValidationError({"record": "Record not found."})
        if record.record_version != expected_record_version:
            raise RecordVersionConflict()
        _require_writable_application(record.entity)
        restrict_referenced_record_delete(organization=organization, record=record)
        release_record_unique_values(organization=organization, record=record)
        previous_snapshot, previous_deleted = previous_revision_state(
            organization=organization,
            record=record,
        )
        record.deleted_at = timezone.now()
        record.record_version = record.record_version + 1
        record.updated_by = actor
        record.save()
        revision_id = uuid4()
        audit_event = append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity_record",
            target_id=record.id,
            event="record.delete",
            after={
                "entityId": str(record.entity_id),
                "recordVersion": record.record_version,
                "revisionId": str(revision_id),
                "deletedAt": record.deleted_at.isoformat(),
            },
        )
        append_record_revision(
            organization=organization,
            record=record,
            actor=actor,
            event=RecordRevision.Event.DELETE,
            audit_event=audit_event,
            previous_snapshot=previous_snapshot,
            previous_deleted=previous_deleted,
            revision_id=revision_id,
        )
        return record


def _restore_writable_payload(
    *,
    stored: dict[str, Any],
    definitions: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for field_id, definition in definitions.items():
        if definition["status"] not in (
            EntityField.Status.ACTIVE,
            EntityField.Status.DEPRECATED,
        ):
            continue
        if definition["readOnly"] or is_system_family(definition["type"]):
            continue
        if field_id in stored:
            payload[field_id] = stored[field_id]
    return payload


def restore_entity_record(
    *,
    organization: Organization,
    actor: User,
    decision: GrantDecision,
    record_id: UUID,
    expected_record_version: int,
) -> EntityRecord:
    with transaction.atomic():
        located = (
            queryset_for_record_scope(
                EntityRecord.objects.filter(
                    organization=organization,
                    deleted_at__isnull=False,
                ),
                organization=organization,
                actor=actor,
                decision=decision,
            )
            .filter(pk=record_id)
            .first()
        )
        if located is None:
            raise ValidationError({"record": "Record not found."})
        entity = _lock_application_and_entity_for_write(
            organization=organization,
            entity_id=located.entity_id,
        )
        record = (
            queryset_for_record_scope(
                EntityRecord.objects.select_for_update().filter(
                    organization=organization,
                    deleted_at__isnull=False,
                ),
                organization=organization,
                actor=actor,
                decision=decision,
            )
            .filter(pk=record_id)
            .first()
        )
        if record is None:
            raise ValidationError({"record": "Record not found."})
        if record.record_version != expected_record_version:
            raise RecordVersionConflict()
        _require_writable_application(entity)
        schema_version = _schema_version(
            organization=organization,
            entity=record.entity,
            schema_version_id=entity.active_version_id or record.schema_version_id,
        )
        stored = record.data if isinstance(record.data, dict) else {}
        definitions = load_record_definitions(
            organization=organization,
            entity=record.entity,
            schema_version=schema_version,
        )
        canonical = validate_record_write(
            organization=organization,
            entity=record.entity,
            schema_version=schema_version,
            payload=_restore_writable_payload(stored=stored, definitions=definitions),
            stored=stored,
        )
        previous_snapshot, previous_deleted = previous_revision_state(
            organization=organization,
            record=record,
        )
        record.data = retain_historical_values(
            stored=stored,
            canonical=canonical,
            definitions=definitions,
        )
        record.data = {**stored, **record.data}
        record.schema_version = schema_version
        record.deleted_at = None
        record.record_version = record.record_version + 1
        record.updated_by = actor
        record.save()
        sync_record_links(
            organization=organization,
            record=record,
            schema_version=schema_version,
            payload=record.data if isinstance(record.data, dict) else {},
        )
        sync_record_unique_values(
            organization=organization,
            record=record,
            schema_version=schema_version,
            payload=record.data if isinstance(record.data, dict) else {},
        )
        revision_id = uuid4()
        audit_event = append_audit_event(
            organization=organization,
            actor=actor,
            target_type="entity_record",
            target_id=record.id,
            event="record.restore",
            after={
                "entityId": str(record.entity_id),
                "schemaVersionId": str(record.schema_version_id),
                "recordVersion": record.record_version,
                "revisionId": str(revision_id),
                "fieldIds": sorted(record.data),
            },
        )
        append_record_revision(
            organization=organization,
            record=record,
            actor=actor,
            event=RecordRevision.Event.RESTORE,
            audit_event=audit_event,
            previous_snapshot=previous_snapshot,
            previous_deleted=previous_deleted,
            revision_id=revision_id,
        )
        return record
