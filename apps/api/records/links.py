from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.lookup_fields import canonical_lookup_id
from entities.models import EntityField, EntityVersion
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import readable_field_ids
from policy.resolution import AuthorizationTarget, GrantDecision
from records.access import queryset_for_record_scope
from records.models import EntityRecord, RecordLink
from records.validation import load_record_definitions
from tenancy.models import Membership, Organization

_CYCLE_WALK_LIMIT = 32


def lookup_delete_policy(configuration: Any) -> str:
    if isinstance(configuration, dict) and configuration.get("deletePolicy") == "restrict":
        return "restrict"
    return "restrict"


def _proposed_lookup_targets(
    *,
    organization: Organization,
    record: EntityRecord,
    schema_version: EntityVersion,
    payload: dict[str, Any],
) -> list[tuple[str, EntityRecord, EntityField]]:
    definitions = load_record_definitions(
        organization=organization,
        entity=record.entity,
        schema_version=schema_version,
    )
    proposed: list[tuple[str, EntityRecord, EntityField]] = []
    for field_id, definition in definitions.items():
        if definition["type"] != "lookup":
            continue
        if field_id not in payload:
            continue
        value = payload[field_id]
        if value is None:
            continue
        target_id = canonical_lookup_id(value)
        configuration = definition["configuration"]
        target_entity_id = configuration.get("targetEntityId")
        if not isinstance(target_entity_id, str):
            raise ValidationError({field_id: "Lookup fields need a target entity."})
        target = EntityRecord.objects.filter(
            organization=organization,
            entity_id=UUID(target_entity_id),
            pk=target_id,
            deleted_at__isnull=True,
        ).first()
        if target is None:
            raise ValidationError(
                {field_id: "Lookup values must reference an active target record."}
            )
        source_field = EntityField.objects.filter(
            organization=organization,
            entity=record.entity,
            pk=field_id,
        ).first()
        if source_field is None:
            raise ValidationError({field_id: "Lookup fields must exist on the entity."})
        proposed.append((field_id, target, source_field))
    return proposed


def assert_no_lookup_cycle(
    *,
    organization: Organization,
    record: EntityRecord,
    targets: list[EntityRecord],
) -> None:
    frontier = [target.id for target in targets]
    seen: set[UUID] = set()
    depth = 0
    while frontier and depth < _CYCLE_WALK_LIMIT:
        if record.id in frontier:
            raise ValidationError({"data": "Lookup links cannot form a cycle."})
        current = [record_id for record_id in frontier if record_id not in seen]
        if not current:
            return
        seen.update(current)
        frontier = list(
            RecordLink.objects.filter(
                organization=organization,
                source_record_id__in=current,
                source_record__deleted_at__isnull=True,
            ).values_list("target_record_id", flat=True)
        )
        depth += 1
    if frontier:
        raise ValidationError({"data": "Lookup links cannot form a cycle."})


def sync_record_links(
    *,
    organization: Organization,
    record: EntityRecord,
    schema_version: EntityVersion,
    payload: dict[str, Any],
) -> None:
    proposed = _proposed_lookup_targets(
        organization=organization,
        record=record,
        schema_version=schema_version,
        payload=payload,
    )
    assert_no_lookup_cycle(
        organization=organization,
        record=record,
        targets=[target for _field_id, target, _source_field in proposed],
    )
    RecordLink.objects.filter(organization=organization, source_record=record).delete()
    for _field_id, target, source_field in proposed:
        RecordLink.objects.create(
            organization=organization,
            source_record=record,
            source_entity=record.entity,
            source_field=source_field,
            relationship_id=source_field.id,
            target_record=target,
            target_entity=target.entity,
        )


def restrict_referenced_record_delete(*, organization: Organization, record: EntityRecord) -> None:
    incoming = (
        RecordLink.objects.select_for_update()
        .filter(
            organization=organization,
            target_record=record,
            source_record__deleted_at__isnull=True,
        )
        .exists()
    )
    if incoming:
        from records.exceptions import RecordDependencyExists

        raise RecordDependencyExists()
    RecordLink.objects.filter(organization=organization, source_record=record).delete()


def assemble_lookup_displays(
    *,
    organization: Organization,
    record: EntityRecord,
    membership: Membership,
    actor: User,
    data: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    definitions = load_record_definitions(
        organization=organization,
        entity=record.entity,
        schema_version=record.schema_version,
    )
    lookup_ids = [
        UUID(field_id)
        for field_id, definition in definitions.items()
        if definition["type"] == "lookup" and field_id in data
    ]
    readable = readable_field_ids(membership=membership, field_ids=lookup_ids)
    decision: GrantDecision = authorize(
        membership=membership,
        action="record.read",
        target=AuthorizationTarget(organization_id=organization.id),
    )
    displays: dict[str, dict[str, Any]] = {}
    for field_id in readable:
        raw_value = data.get(field_id)
        if not isinstance(raw_value, str):
            displays[field_id] = {"recordId": None, "missing": True}
            continue
        target = (
            queryset_for_record_scope(
                EntityRecord.objects.filter(
                    organization=organization,
                    deleted_at__isnull=True,
                ),
                organization=organization,
                actor=actor,
                decision=decision,
            )
            .filter(pk=raw_value)
            .first()
        )
        displays[field_id] = {
            "recordId": raw_value,
            "missing": target is None,
        }
    return displays
