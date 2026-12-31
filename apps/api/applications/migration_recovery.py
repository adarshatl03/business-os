"""Migration recovery verification. Reports counts only; never rewrites snapshots."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from applications.models import Application
from entities.models import Entity, EntityVersion
from records.models import EntityRecord, RecordUniqueValue
from records.unique import proposed_unique_reservations
from tenancy.models import Organization

IRREVERSIBLE_TRANSFORMS = (
    "typeChange",
    "precisionOrScale",
    "relationshipTarget",
    "uniqueConstraint",
)

RECOVERY_POLICY = (
    "Failed transactional execution leaves the previous published pointer intact. "
    "Retry after backfill with a new dry-run. Compatible rollback republishes an older "
    "snapshot only when live records still satisfy it. Irreversible transforms recover "
    "through restore and reconciliation, not by rewriting a published snapshot."
)


def verify_application_recovery(
    *,
    organization: Organization,
    application_id: UUID,
) -> dict[str, Any]:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    entities = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).order_by("id")
    )
    live_record_count = 0
    schema_pin_mismatch_count = 0
    unique_mismatch_count = 0
    unique_reservation_count = 0
    for entity in entities:
        records = list(
            EntityRecord.objects.filter(
                organization=organization,
                entity=entity,
                deleted_at__isnull=True,
            )
            .select_related("schema_version")
            .order_by("id")
        )
        live_record_count += len(records)
        unique_reservation_count += RecordUniqueValue.objects.filter(
            organization=organization,
            entity=entity,
            record__deleted_at__isnull=True,
        ).count()
        for record in records:
            schema_version = record.schema_version
            if not _schema_belongs_to_entity(
                organization=organization,
                entity=entity,
                schema_version=schema_version,
            ):
                schema_pin_mismatch_count += 1
                continue
            unique_mismatch_count += _unique_mismatch_count(
                organization=organization,
                record=record,
                schema_version=schema_version,
            )
    recoverable = schema_pin_mismatch_count == 0 and unique_mismatch_count == 0
    return {
        "applicationId": str(application.id),
        "activeVersionId": (
            str(application.active_version_id) if application.active_version_id else None
        ),
        "liveRecordCount": live_record_count,
        "uniqueReservationCount": unique_reservation_count,
        "schemaPinMismatchCount": schema_pin_mismatch_count,
        "uniqueMismatchCount": unique_mismatch_count,
        "recoverable": recoverable,
        "recoveryPolicy": RECOVERY_POLICY,
        "irreversibleTransforms": list(IRREVERSIBLE_TRANSFORMS),
    }


def _schema_belongs_to_entity(
    *,
    organization: Organization,
    entity: Entity,
    schema_version: EntityVersion | None,
) -> bool:
    if schema_version is None:
        return False
    return (
        schema_version.organization_id == organization.id and schema_version.entity_id == entity.id
    )


def _unique_mismatch_count(
    *,
    organization: Organization,
    record: EntityRecord,
    schema_version: EntityVersion,
) -> int:
    payload = record.data if isinstance(record.data, dict) else {}
    expected = {
        (str(field.id), canonical)
        for field, canonical in proposed_unique_reservations(
            organization=organization,
            record=record,
            schema_version=schema_version,
            payload=payload,
        )
    }
    actual = {
        (str(row.field_id), row.canonical_value)
        for row in RecordUniqueValue.objects.filter(
            organization=organization,
            record=record,
        )
    }
    return 0 if expected == actual else 1
