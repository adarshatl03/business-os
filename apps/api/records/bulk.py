"""Capped bulk record operations with per-record authorization and result reporting."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied

from identity.models import User
from policy.authorization import authorize
from policy.resolution import AuthorizationTarget
from records.exceptions import RecordDependencyExists, RecordVersionConflict
from records.models import EntityRecord
from records.services import delete_entity_record
from tenancy.models import Membership, Organization

MAX_BULK_RECORDS = 50


def bulk_delete_entity_records(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    entity_id: UUID,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    items = _canonical_bulk_records(records)
    results: list[dict[str, Any]] = []
    succeeded = 0
    for item in items:
        record_id = item["id"]
        expected_record_version = item["recordVersion"]
        decision = authorize(
            membership=membership,
            action="record.delete",
            target=AuthorizationTarget(
                organization_id=organization.id,
                entity_id=entity_id,
                record_id=record_id,
            ),
        )
        if not decision.allowed:
            results.append(_failure(record_id, "PERMISSION_DENIED", "Record not found."))
            continue
        located = EntityRecord.objects.filter(
            organization=organization,
            entity_id=entity_id,
            pk=record_id,
            deleted_at__isnull=True,
        ).first()
        if located is None:
            results.append(_failure(record_id, "NOT_FOUND", "Record not found."))
            continue
        try:
            delete_entity_record(
                organization=organization,
                actor=actor,
                decision=decision,
                record_id=record_id,
                expected_record_version=expected_record_version,
            )
        except RecordVersionConflict:
            results.append(
                _failure(
                    record_id,
                    "RECORD_VERSION_CONFLICT",
                    "The record changed. Reload and try again.",
                )
            )
            continue
        except RecordDependencyExists:
            results.append(
                _failure(
                    record_id,
                    "DEPENDENCY_EXISTS",
                    "Remove lookup references before deleting this record.",
                )
            )
            continue
        except PermissionDenied:
            results.append(_failure(record_id, "PERMISSION_DENIED", "Record not found."))
            continue
        except ValidationError:
            results.append(_failure(record_id, "NOT_FOUND", "Record not found."))
            continue
        succeeded += 1
        results.append({"id": str(record_id), "status": "deleted"})
    return {
        "requested": len(items),
        "succeeded": succeeded,
        "failed": len(items) - succeeded,
        "results": results,
    }


def _canonical_bulk_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(records, list) or not records:
        raise ValidationError({"records": "Select at least one record."})
    if len(records) > MAX_BULK_RECORDS:
        raise ValidationError({"records": "Bulk operations are limited to 50 records."})
    canonical: list[dict[str, Any]] = []
    seen: set[UUID] = set()
    for item in records:
        if not isinstance(item, dict):
            raise ValidationError({"records": "Each bulk record must be an object."})
        unknown = sorted(set(item) - {"id", "recordVersion"})
        if unknown:
            raise ValidationError({unknown[0]: "Unknown request keys are not allowed."})
        try:
            record_id = UUID(str(item.get("id")))
        except (TypeError, ValueError) as exc:
            raise ValidationError({"records": "Record IDs must be UUIDs."}) from exc
        version = item.get("recordVersion")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            raise ValidationError({"recordVersion": "recordVersion must be a positive integer."})
        if record_id in seen:
            raise ValidationError({"records": "Bulk record IDs must be unique."})
        seen.add(record_id)
        canonical.append({"id": record_id, "recordVersion": version})
    return canonical


def _failure(record_id: UUID, code: str, message: str) -> dict[str, Any]:
    return {
        "id": str(record_id),
        "status": "failed",
        "code": code,
        "message": message,
    }
