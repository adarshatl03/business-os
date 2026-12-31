"""Bounded transactional schema migration execution."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from applications.exceptions import DraftInvalid, DraftRevisionConflict, MigrationRequired
from applications.migration_history import (
    complete_schema_migration_run,
    fail_schema_migration_run,
    start_schema_migration_run,
)
from applications.migration_preview import _build_report
from applications.models import Application, ApplicationVersion, SchemaMigrationPreview
from applications.publish import publish_application
from applications.schema_compat import BLOCKED
from audit.services import append_audit_event
from entities.models import Entity
from identity.models import User
from records.models import EntityRecord
from records.unique import sync_record_unique_values
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization

CONCURRENCY_POLICY = (
    "Lock the application, then entities by id, then live records by id. "
    "Re-scan the approved draft revision. Publish only inside the same transaction."
)


def execute_schema_migration(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    preview_id: UUID,
    expected_draft_revision: int,
) -> tuple[Application, ApplicationVersion, dict[str, Any]]:
    require_organization_action(organization, "applications")
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    preview = SchemaMigrationPreview.objects.filter(
        organization=organization,
        application=application,
        pk=preview_id,
    ).first()
    if preview is None:
        raise ValidationError({"preview": "Preview not found."})
    run = start_schema_migration_run(
        actor=actor,
        organization=organization,
        application=application,
        preview=preview,
    )
    report: dict[str, Any] | None = None
    try:
        with transaction.atomic():
            application = (
                Application.objects.select_for_update()
                .filter(organization=organization, pk=application_id)
                .first()
            )
            if application is None:
                raise ValidationError({"application": "Application not found."})
            if application.draft_revision != expected_draft_revision:
                raise DraftRevisionConflict()
            preview = (
                SchemaMigrationPreview.objects.select_for_update()
                .filter(
                    organization=organization,
                    application=application,
                    pk=preview_id,
                )
                .first()
            )
            if preview is None:
                raise ValidationError({"preview": "Preview not found."})
            if preview.approved_at is None:
                raise ValidationError({"preview": "Approve the dry-run before execution."})
            if preview.draft_revision != application.draft_revision:
                raise DraftRevisionConflict()
            entities = list(
                Entity.objects.select_for_update()
                .filter(organization=organization, application=application)
                .order_by("id")
            )
            for entity in entities:
                list(
                    EntityRecord.objects.select_for_update()
                    .filter(
                        organization=organization,
                        entity=entity,
                        deleted_at__isnull=True,
                    )
                    .order_by("id")
                )
            report = _build_report(organization=organization, application=application)
            if report["classification"] == BLOCKED:
                raise ValidationError({"preview": "Blocked schema changes cannot be executed."})
            if report["invalidRowCount"]:
                raise ValidationError(
                    {"preview": "Resolve invalid rows before executing this migration."}
                )
            application, version = publish_application(
                actor=actor,
                organization=organization,
                application_id=application.id,
                expected_draft_revision=expected_draft_revision,
                allow_migration=True,
            )
            _rebuild_unique_reservations(organization=organization, entities=entities)
            _pin_live_records_to_published_schema(organization=organization, entities=entities)
            complete_schema_migration_run(
                organization=organization,
                run=run,
                report=report,
                published_version_id=version.id,
            )
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="application",
                target_id=application.id,
                event="application.migration.execute",
                after={
                    "previewId": str(preview.id),
                    "runId": str(run.id),
                    "draftRevision": application.draft_revision,
                    "versionId": str(version.id),
                    "checksum": preview.checksum,
                    "concurrencyPolicy": CONCURRENCY_POLICY,
                },
            )
            return application, version, report
    except (DraftInvalid, DraftRevisionConflict, MigrationRequired, ValidationError) as exc:
        fail_schema_migration_run(
            organization=organization,
            run_id=run.id,
            application_id=application_id,
            exc=exc,
            report=report,
        )
        raise
    except Exception as exc:
        fail_schema_migration_run(
            organization=organization,
            run_id=run.id,
            application_id=application_id,
            exc=exc,
            report=report,
        )
        raise


def _rebuild_unique_reservations(
    *,
    organization: Organization,
    entities: list[Entity],
) -> None:
    for entity in entities:
        entity.refresh_from_db()
        schema_version = entity.active_version
        if schema_version is None:
            continue
        records = EntityRecord.objects.filter(
            organization=organization,
            entity=entity,
            deleted_at__isnull=True,
        ).order_by("id")
        for record in records:
            payload = record.data if isinstance(record.data, dict) else {}
            sync_record_unique_values(
                organization=organization,
                record=record,
                schema_version=schema_version,
                payload=payload,
            )


def _pin_live_records_to_published_schema(
    *,
    organization: Organization,
    entities: list[Entity],
) -> None:
    for entity in entities:
        entity.refresh_from_db()
        schema_version = entity.active_version
        if schema_version is None:
            continue
        EntityRecord.objects.filter(
            organization=organization,
            entity=entity,
            deleted_at__isnull=True,
        ).update(schema_version=schema_version)
