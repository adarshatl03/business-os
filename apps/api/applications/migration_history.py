"""Migration execute history, progress, failures and reconciliation reports."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.exceptions import APIException

from applications.exceptions import DraftInvalid, DraftRevisionConflict, MigrationRequired
from applications.migration_recovery import verify_application_recovery
from applications.models import Application, SchemaMigrationPreview, SchemaMigrationRun
from identity.models import User
from tenancy.models import Organization

HISTORY_LIMIT = 50


def list_schema_migration_history(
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
    runs = list(
        SchemaMigrationRun.objects.filter(
            organization=organization,
            application=application,
        )
        .select_related("preview")
        .order_by("-started_at", "-id")[:HISTORY_LIMIT]
    )
    return {
        "applicationId": str(application.id),
        "runs": [_run_payload(run) for run in runs],
    }


def get_schema_migration_run(
    *,
    organization: Organization,
    application_id: UUID,
    run_id: UUID,
) -> dict[str, Any]:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    run = (
        SchemaMigrationRun.objects.filter(
            organization=organization,
            application=application,
            pk=run_id,
        )
        .select_related("preview")
        .first()
    )
    if run is None:
        raise ValidationError({"run": "Migration run not found."})
    return _run_payload(run)


def start_schema_migration_run(
    *,
    actor: User,
    organization: Organization,
    application: Application,
    preview: SchemaMigrationPreview,
) -> SchemaMigrationRun:
    run = SchemaMigrationRun(
        organization=organization,
        application=application,
        preview=preview,
        draft_revision=application.draft_revision,
        status=SchemaMigrationRun.Status.RUNNING,
        progress=0,
        executed_by=actor,
        previewed_by=preview.created_by,
        approved_by=preview.approved_by,
        source_version_id=application.active_version_id,
        started_at=timezone.now(),
    )
    run.full_clean()
    run.save()
    return run


def complete_schema_migration_run(
    *,
    organization: Organization,
    run: SchemaMigrationRun,
    report: dict[str, Any],
    published_version_id: UUID,
) -> None:
    recovery = verify_application_recovery(
        organization=organization,
        application_id=run.application_id,
    )
    run.status = SchemaMigrationRun.Status.SUCCEEDED
    run.progress = 100
    run.published_version_id = published_version_id
    run.impacted_record_count = int(report.get("impactedRecordCount") or 0)
    run.invalid_row_count = int(report.get("invalidRowCount") or 0)
    run.scanned_record_count = int(report.get("scannedRecordCount") or 0)
    run.failure_code = ""
    run.failure_message = ""
    run.reconciliation = _reconciliation_payload(recovery, published_version_id)
    run.finished_at = timezone.now()
    run.full_clean()
    run.save(
        update_fields=[
            "status",
            "progress",
            "published_version_id",
            "impacted_record_count",
            "invalid_row_count",
            "scanned_record_count",
            "failure_code",
            "failure_message",
            "reconciliation",
            "finished_at",
        ]
    )


def fail_schema_migration_run(
    *,
    organization: Organization,
    run_id: UUID,
    application_id: UUID,
    exc: BaseException,
    report: dict[str, Any] | None = None,
) -> None:
    run = SchemaMigrationRun.objects.filter(
        organization=organization,
        application_id=application_id,
        pk=run_id,
    ).first()
    if run is None or run.status != SchemaMigrationRun.Status.RUNNING:
        return
    recovery: dict[str, Any] | None = None
    try:
        recovery = verify_application_recovery(
            organization=organization,
            application_id=application_id,
        )
    except ValidationError:
        recovery = None
    payload = report or {}
    run.status = SchemaMigrationRun.Status.FAILED
    run.progress = 0
    run.impacted_record_count = int(payload.get("impactedRecordCount") or 0)
    run.invalid_row_count = int(payload.get("invalidRowCount") or 0)
    run.scanned_record_count = int(payload.get("scannedRecordCount") or 0)
    run.failure_code, run.failure_message = _failure_details(exc)
    run.reconciliation = _reconciliation_payload(
        recovery,
        recovery["activeVersionId"] if recovery else run.source_version_id,
    )
    run.finished_at = timezone.now()
    run.full_clean()
    run.save(
        update_fields=[
            "status",
            "progress",
            "impacted_record_count",
            "invalid_row_count",
            "scanned_record_count",
            "failure_code",
            "failure_message",
            "reconciliation",
            "finished_at",
        ]
    )


def _run_payload(run: SchemaMigrationRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "applicationId": str(run.application_id),
        "previewId": str(run.preview_id),
        "draftRevision": run.draft_revision,
        "status": run.status,
        "progress": run.progress,
        "executedById": str(run.executed_by_id) if run.executed_by_id else None,
        "previewedById": str(run.previewed_by_id) if run.previewed_by_id else None,
        "approvedById": str(run.approved_by_id) if run.approved_by_id else None,
        "sourceVersionId": str(run.source_version_id) if run.source_version_id else None,
        "publishedVersionId": (str(run.published_version_id) if run.published_version_id else None),
        "impactedRecordCount": run.impacted_record_count,
        "invalidRowCount": run.invalid_row_count,
        "scannedRecordCount": run.scanned_record_count,
        "failureCode": run.failure_code or None,
        "failureMessage": run.failure_message or None,
        "reconciliation": run.reconciliation or {},
        "startedAt": run.started_at,
        "finishedAt": run.finished_at,
    }


def _reconciliation_payload(
    recovery: dict[str, Any] | None,
    published_version_id: UUID | str | None,
) -> dict[str, Any]:
    if recovery is None:
        return {
            "activeVersionId": str(published_version_id) if published_version_id else None,
            "liveRecordCount": 0,
            "uniqueReservationCount": 0,
            "schemaPinMismatchCount": 0,
            "uniqueMismatchCount": 0,
            "recoverable": False,
        }
    return {
        "activeVersionId": recovery["activeVersionId"],
        "liveRecordCount": recovery["liveRecordCount"],
        "uniqueReservationCount": recovery["uniqueReservationCount"],
        "schemaPinMismatchCount": recovery["schemaPinMismatchCount"],
        "uniqueMismatchCount": recovery["uniqueMismatchCount"],
        "recoverable": recovery["recoverable"],
    }


def _failure_details(exc: BaseException) -> tuple[str, str]:
    if isinstance(exc, DraftRevisionConflict):
        return "DRAFT_REVISION_CONFLICT", str(exc.default_detail)
    if isinstance(exc, DraftInvalid):
        return "DRAFT_INVALID", str(exc.default_detail)
    if isinstance(exc, MigrationRequired):
        return "MIGRATION_REQUIRED", str(exc.default_detail)
    if isinstance(exc, ValidationError):
        message_dict = getattr(exc, "message_dict", None)
        if message_dict:
            first = next(iter(message_dict.values()))
            if isinstance(first, (list, tuple)) and first:
                message = str(first[0])
            else:
                message = str(first)
        else:
            message = "; ".join(str(item) for item in getattr(exc, "messages", [str(exc)]))
        return "VALIDATION_FAILED", message[:240]
    if isinstance(exc, APIException):
        code = str(getattr(exc, "default_code", "ERROR")).upper()
        return code, str(exc.detail)[:240]
    return "MIGRATION_FAILED", "The migration did not complete."
