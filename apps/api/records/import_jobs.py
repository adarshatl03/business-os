"""Durable import commit jobs with bounded batches and tenant context."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied

from audit.services import append_audit_event
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import reject_unwritable_keys
from policy.resolution import AuthorizationTarget
from records.canonical import canonical_field_id
from records.exceptions import IdempotencyKeyReused, RecordUniqueConflict
from records.idempotency import hash_record_create
from records.import_format import parse_import_cell
from records.import_preview import (
    _load_entity,
    _require_writable_application,
    _validated_mapping,
    importable_fields,
)
from records.import_validate import validate_import_preview_rows
from records.links import restrict_referenced_record_delete
from records.models import EntityRecord, ImportJob, ImportPreview, RecordRevision
from records.revisions import append_record_revision, previous_revision_state
from records.schema_read import get_published_entity_schema
from records.services import _lock_application_and_entity_for_write, create_entity_record
from records.unique import release_record_unique_values
from tenancy.lifecycle import require_organization_action
from tenancy.models import Membership, Organization
from tenancy.testing import bind_tenant

JOB_TTL = timedelta(hours=24)
SAFE_FAILURE = "Import job failed."
SAFE_CANCELLED = "Import job cancelled."
SAFE_AUTH = "Import authorization is no longer valid."


def _invalid(message: str) -> ValidationError:
    return ValidationError({"import": message})


def _batch_size() -> int:
    size = int(getattr(settings, "IMPORT_BATCH_SIZE", 100))
    return size if size >= 1 else 1


def hash_import_commit(
    *,
    preview_id: UUID,
    schema_version_id: UUID,
    mapping: dict[str, Any],
) -> str:
    payload = {
        "previewId": str(preview_id),
        "schemaVersionId": str(schema_version_id),
        "mapping": mapping,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _job_payload(job: ImportJob) -> dict[str, Any]:
    committed = job.status == ImportJob.Status.SUCCEEDED
    return {
        "id": job.id,
        "organizationId": job.organization_id,
        "previewId": job.preview_id,
        "entityId": job.entity_id,
        "schemaVersionId": job.schema_version_id,
        "status": job.status,
        "statusUrl": f"/api/v1/organizations/{job.organization_id}/import-jobs/{job.id}",
        "batchSize": job.batch_size,
        "rowCount": job.row_count,
        "processedCount": job.processed_count,
        "createdCount": job.created_count if committed else 0,
        "errorCount": job.error_count,
        "retryable": job.status in {ImportJob.Status.QUEUED, ImportJob.Status.RUNNING},
        "lastError": job.last_error or None,
        "recordsCommitted": committed,
        "createdAt": job.created_at,
        "updatedAt": job.updated_at,
        "startedAt": job.started_at,
        "finishedAt": job.finished_at,
        "expiresAt": job.expires_at,
    }


def _load_preview(
    *,
    organization: Organization,
    actor: User,
    preview_id: UUID,
    for_update: bool = False,
) -> ImportPreview:
    query = ImportPreview.objects.select_related("entity", "entity__application")
    if for_update:
        query = query.select_for_update()
    preview = query.filter(
        organization=organization,
        pk=preview_id,
        actor=actor,
        expires_at__gt=timezone.now(),
    ).first()
    if preview is None:
        raise ValidationError({"import": "Import preview not found."})
    return preview


def _load_job(
    *,
    organization: Organization,
    actor: User,
    job_id: UUID,
    for_update: bool = False,
) -> ImportJob:
    query = ImportJob.objects.select_related("preview", "entity", "entity__application")
    if for_update:
        query = query.select_for_update()
    job = query.filter(
        organization=organization,
        pk=job_id,
        actor=actor,
        expires_at__gt=timezone.now(),
    ).first()
    if job is None:
        raise ValidationError({"import": "Import job not found."})
    return job


def _active_membership(*, organization: Organization, actor: User) -> Membership:
    membership = (
        Membership.objects.select_related("organization")
        .filter(
            organization=organization,
            user=actor,
            status=Membership.Status.ACTIVE,
        )
        .first()
    )
    if membership is None:
        raise ValidationError({"import": SAFE_AUTH})
    return membership


def enqueue_import_commit(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    preview_id: UUID,
    idempotency_key: str,
    schema_version_id: UUID | None = None,
) -> dict[str, Any]:
    with transaction.atomic():
        preview = _load_preview(
            organization=organization,
            actor=actor,
            preview_id=preview_id,
            for_update=True,
        )
        _require_writable_application(preview.entity)
        if schema_version_id is not None and schema_version_id != preview.schema_version_id:
            raise _invalid("Import schema version does not match the preview.")
        schema = get_published_entity_schema(
            organization=organization,
            entity_id=preview.entity_id,
            schema_version_id=preview.schema_version_id,
        )
        fields = list(schema.get("fields") or [])
        importable = importable_fields(membership=membership, fields=fields)
        mapping = None
        if isinstance(preview.mapping, dict):
            mapping = _validated_mapping(
                preview.mapping,
                headers=list(preview.headers),
                fields=importable,
            )
        if mapping is None:
            raise _invalid("Import mapping is required before commit.")
        request_hash = hash_import_commit(
            preview_id=preview.id,
            schema_version_id=preview.schema_version_id,
            mapping=mapping,
        )
        existing = (
            ImportJob.objects.select_for_update()
            .filter(
                organization=organization,
                actor=actor,
                idempotency_key=idempotency_key,
            )
            .first()
        )
        if existing is not None:
            if existing.request_hash != request_hash:
                raise IdempotencyKeyReused()
            return _job_payload(existing)
        preview_job = (
            ImportJob.objects.select_for_update()
            .filter(organization=organization, preview=preview)
            .first()
        )
        if preview_job is not None:
            raise _invalid("This import preview already has a commit job.")
        validation = validate_import_preview_rows(
            organization=organization,
            membership=membership,
            preview=preview,
            mapping=mapping,
            fields=fields,
        )
        if validation["invalidRowCount"] or validation["duplicateCandidateCount"]:
            raise _invalid("Import preview has row errors or duplicate candidates.")
        job = ImportJob.objects.create(
            organization=organization,
            preview=preview,
            entity=preview.entity,
            schema_version_id=preview.schema_version_id,
            actor=actor,
            mapping=mapping,
            status=ImportJob.Status.QUEUED,
            batch_size=_batch_size(),
            row_count=preview.row_count,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            expires_at=timezone.now() + JOB_TTL,
        )
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="import_job",
            target_id=job.id,
            event="import.job.enqueue",
            after={
                "previewId": str(preview.id),
                "rowCount": job.row_count,
                "batchSize": job.batch_size,
            },
        )
    return _job_payload(job)


def get_import_job(
    *,
    organization: Organization,
    actor: User,
    job_id: UUID,
) -> dict[str, Any]:
    return _job_payload(_load_job(organization=organization, actor=actor, job_id=job_id))


def cancel_import_job(
    *,
    organization: Organization,
    actor: User,
    job_id: UUID,
) -> dict[str, Any]:
    with transaction.atomic():
        job = _load_job(
            organization=organization,
            actor=actor,
            job_id=job_id,
            for_update=True,
        )
        if job.status == ImportJob.Status.QUEUED:
            job.status = ImportJob.Status.CANCELLED
            job.last_error = SAFE_CANCELLED
            job.finished_at = timezone.now()
            job.save(update_fields=["status", "last_error", "finished_at", "updated_at"])
        elif job.status == ImportJob.Status.RUNNING:
            job.status = ImportJob.Status.CANCEL_REQUESTED
            job.save(update_fields=["status", "updated_at"])
        elif job.status == ImportJob.Status.CANCEL_REQUESTED:
            pass
        elif job.status == ImportJob.Status.CANCELLED:
            return _job_payload(job)
        else:
            raise _invalid("Import job can no longer be cancelled.")
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="import_job",
            target_id=job.id,
            event="import.job.cancel",
            after={"status": job.status},
        )
    if job.status == ImportJob.Status.CANCEL_REQUESTED:
        process_import_job(organization_id=organization.id, job_id=job.id)
        job.refresh_from_db()
    return _job_payload(job)


def _row_payload(
    *,
    preview: ImportPreview,
    mapping: dict[str, Any],
    row: list[str],
    fields: list[dict[str, Any]],
    timezone_name: str,
) -> dict[str, Any]:
    field_by_id = {
        canonical_field_id(field.get("id")): field
        for field in fields
        if isinstance(field, dict) and field.get("id")
    }
    header_index = {header: index for index, header in enumerate(preview.headers)}
    payload: dict[str, Any] = {}
    for column in mapping.get("columns") or []:
        header = str(column["header"])
        field_id = canonical_field_id(column["fieldId"])
        field = field_by_id.get(field_id) or {"id": field_id, "fieldType": ""}
        raw = row[header_index[header]] if header in header_index else ""
        parsed = parse_import_cell(field, raw, timezone_name=timezone_name)
        if parsed is None:
            continue
        payload[field_id] = parsed
    return payload


def _compensate_created_records(job: ImportJob) -> None:
    record_ids = [UUID(str(item)) for item in job.created_record_ids]
    for record_id in reversed(record_ids):
        _lock_application_and_entity_for_write(
            organization=job.organization,
            entity_id=job.entity_id,
        )
        record = (
            EntityRecord.objects.select_for_update()
            .filter(
                organization=job.organization,
                pk=record_id,
                deleted_at__isnull=True,
            )
            .first()
        )
        if record is None:
            continue
        restrict_referenced_record_delete(organization=job.organization, record=record)
        release_record_unique_values(organization=job.organization, record=record)
        previous_snapshot, previous_deleted = previous_revision_state(
            organization=job.organization,
            record=record,
        )
        record.deleted_at = timezone.now()
        record.record_version = record.record_version + 1
        record.updated_by = job.actor
        record.save()
        revision_id = uuid4()
        audit_event = append_audit_event(
            organization=job.organization,
            actor=job.actor,
            target_type="entity_record",
            target_id=record.id,
            event="record.delete",
            after={
                "entityId": str(record.entity_id),
                "recordVersion": record.record_version,
                "revisionId": str(revision_id),
                "importJobId": str(job.id),
            },
        )
        append_record_revision(
            organization=job.organization,
            record=record,
            actor=job.actor,
            event=RecordRevision.Event.DELETE,
            audit_event=audit_event,
            previous_snapshot=previous_snapshot,
            previous_deleted=previous_deleted,
            revision_id=revision_id,
        )
    job.created_record_ids = []
    job.created_count = 0


def _fail_job(job: ImportJob, message: str) -> None:
    _compensate_created_records(job)
    job.status = ImportJob.Status.FAILED
    job.last_error = message[:255]
    job.finished_at = timezone.now()
    job.save(
        update_fields=[
            "status",
            "last_error",
            "finished_at",
            "created_record_ids",
            "created_count",
            "updated_at",
        ]
    )
    append_audit_event(
        organization=job.organization,
        actor=job.actor,
        target_type="import_job",
        target_id=job.id,
        event="import.job.fail",
        after={"processedCount": job.processed_count, "errorCount": job.error_count},
    )


def _cancel_job(job: ImportJob) -> None:
    _compensate_created_records(job)
    job.status = ImportJob.Status.CANCELLED
    job.last_error = SAFE_CANCELLED
    job.finished_at = timezone.now()
    job.save(
        update_fields=[
            "status",
            "last_error",
            "finished_at",
            "created_record_ids",
            "created_count",
            "updated_at",
        ]
    )
    append_audit_event(
        organization=job.organization,
        actor=job.actor,
        target_type="import_job",
        target_id=job.id,
        event="import.job.cancelled",
        after={"processedCount": job.processed_count},
    )


def process_import_job(
    *,
    organization_id: UUID,
    job_id: UUID,
    max_batches: int | None = None,
) -> dict[str, Any] | None:
    batches = 0
    while True:
        with transaction.atomic():
            bind_tenant(organization_id)
            organization = Organization.objects.filter(pk=organization_id).first()
            if organization is None:
                return None
            job = (
                ImportJob.objects.select_for_update()
                .select_related("preview", "entity", "entity__application", "actor")
                .filter(organization=organization, pk=job_id)
                .first()
            )
            if job is None:
                return None
            if job.status in {
                ImportJob.Status.SUCCEEDED,
                ImportJob.Status.FAILED,
                ImportJob.Status.CANCELLED,
            }:
                return _job_payload(job)
            if job.status == ImportJob.Status.CANCEL_REQUESTED:
                _cancel_job(job)
                return _job_payload(job)
            try:
                require_organization_action(organization, "records")
                membership = _active_membership(organization=organization, actor=job.actor)
                decision = authorize(
                    membership=membership,
                    action="record.create",
                    target=AuthorizationTarget(
                        organization_id=organization.id,
                        entity_id=job.entity_id,
                    ),
                )
                if not decision.allowed:
                    raise ValidationError({"import": SAFE_AUTH})
                _load_entity(organization=organization, entity_id=job.entity_id)
                _require_writable_application(job.entity)
                schema = get_published_entity_schema(
                    organization=organization,
                    entity_id=job.entity_id,
                    schema_version_id=job.schema_version_id,
                )
                fields = list(schema.get("fields") or [])
            except ValidationError, PermissionDenied:
                _fail_job(job, SAFE_AUTH)
                return _job_payload(job)
            if job.status == ImportJob.Status.QUEUED:
                job.status = ImportJob.Status.RUNNING
                job.started_at = timezone.now()
                job.save(update_fields=["status", "started_at", "updated_at"])
            start = job.next_row_index
            end = min(start + job.batch_size, job.row_count)
            rows = list(job.preview.rows[start:end])
            timezone_name = organization.timezone or "UTC"
            created_ids = list(job.created_record_ids)
            try:
                for offset, row in enumerate(rows):
                    row_index = start + offset
                    payload = _row_payload(
                        preview=job.preview,
                        mapping=job.mapping,
                        row=row,
                        fields=fields,
                        timezone_name=timezone_name,
                    )
                    reject_unwritable_keys(
                        membership=membership,
                        payload=payload,
                        container="data",
                    )
                    record = create_entity_record(
                        organization=organization,
                        actor=job.actor,
                        membership=membership,
                        entity_id=job.entity_id,
                        schema_version_id=job.schema_version_id,
                        data=payload,
                        decision=decision,
                        idempotency_key=f"imp.{job.id.hex}.{row_index}",
                        request_hash=hash_record_create(
                            entity_id=job.entity_id,
                            schema_version_id=job.schema_version_id,
                            data=payload,
                        ),
                    )
                    created_ids.append(str(record.id))
            except ValidationError, RecordUniqueConflict, APIException:
                job.error_count = job.error_count + 1
                job.created_record_ids = created_ids
                _fail_job(job, SAFE_FAILURE)
                return _job_payload(job)
            job.next_row_index = end
            job.processed_count = end
            job.created_count = len(created_ids)
            job.created_record_ids = created_ids
            finished = end >= job.row_count
            if finished:
                job.status = ImportJob.Status.SUCCEEDED
                job.finished_at = timezone.now()
                job.last_error = ""
            job.save(
                update_fields=[
                    "next_row_index",
                    "processed_count",
                    "created_count",
                    "created_record_ids",
                    "status",
                    "finished_at",
                    "last_error",
                    "updated_at",
                ]
            )
            if finished:
                append_audit_event(
                    organization=organization,
                    actor=job.actor,
                    target_type="import_job",
                    target_id=job.id,
                    event="import.job.succeed",
                    after={"createdCount": job.created_count, "rowCount": job.row_count},
                )
                return _job_payload(job)
        batches += 1
        if max_batches is not None and batches >= max_batches:
            with transaction.atomic():
                bind_tenant(organization_id)
                job = ImportJob.objects.filter(organization_id=organization_id, pk=job_id).first()
                return None if job is None else _job_payload(job)


def _queued_import_organization_ids() -> list[UUID]:
    if connection.vendor != "postgresql":
        return []
    with connection.cursor() as cursor:
        cursor.execute("SELECT organization_id FROM records_queued_import_job_organizations()")
        organization_ids: list[UUID] = []
        for row in cursor.fetchall():
            value = row[0]
            organization_ids.append(value if isinstance(value, UUID) else UUID(str(value)))
        return organization_ids


def process_queued_import_jobs(*, organization: Organization | None = None) -> int:
    organization_ids = (
        [organization.id] if organization is not None else _queued_import_organization_ids()
    )
    processed = 0
    for organization_id in organization_ids:
        with transaction.atomic():
            bind_tenant(organization_id)
            job_ids = list(
                ImportJob.objects.filter(
                    organization_id=organization_id,
                    status__in=[
                        ImportJob.Status.QUEUED,
                        ImportJob.Status.RUNNING,
                        ImportJob.Status.CANCEL_REQUESTED,
                    ],
                    expires_at__gt=timezone.now(),
                ).values_list("id", flat=True)
            )
        for job_id in job_ids:
            process_import_job(organization_id=organization_id, job_id=job_id)
            processed += 1
    return processed
