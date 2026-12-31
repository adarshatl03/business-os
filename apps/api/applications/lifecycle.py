"""Application unpublish, republish and archive transitions."""

from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from applications.exceptions import DraftRevisionConflict
from applications.models import Application, ApplicationVersion
from audit.services import append_audit_event
from identity.models import User
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization


def unpublish_application(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
) -> Application:
    return _transition_application(
        actor=actor,
        organization=organization,
        application_id=application_id,
        expected_draft_revision=expected_draft_revision,
        event="application.unpublish",
        allowed_from={Application.Status.PUBLISHED},
        target_status=Application.Status.UNPUBLISHED,
        invalid_message="Only a published application can be unpublished.",
    )


def archive_application(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
) -> Application:
    return _transition_application(
        actor=actor,
        organization=organization,
        application_id=application_id,
        expected_draft_revision=expected_draft_revision,
        event="application.archive",
        allowed_from={
            Application.Status.DRAFT,
            Application.Status.PUBLISHED,
            Application.Status.UNPUBLISHED,
        },
        target_status=Application.Status.ARCHIVED,
        invalid_message="This application cannot be archived.",
    )


def republish_application(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
) -> tuple[Application, ApplicationVersion]:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        if application.status != Application.Status.UNPUBLISHED:
            raise ValidationError(
                {"application": "Only an unpublished application can be republished."}
            )
        if application.active_version_id is None:
            raise ValidationError(
                {"application": "Republish requires a preserved published version."}
            )
        version = ApplicationVersion.objects.filter(
            organization=organization,
            application=application,
            pk=application.active_version_id,
        ).first()
        if version is None:
            raise ValidationError(
                {"application": "Republish requires a preserved published version."}
            )
        if version.source_draft_revision != application.draft_revision:
            raise ValidationError(
                {
                    "application": (
                        "Draft changes after unpublish must be published as a new version."
                    )
                }
            )
        before = {
            "status": application.status,
            "activeVersionId": str(application.active_version_id),
            "draftRevision": application.draft_revision,
        }
        application.status = Application.Status.PUBLISHED
        application.full_clean()
        application.save()
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="application",
            target_id=application.id,
            event="application.republish",
            before=before,
            after={
                "status": application.status,
                "activeVersionId": str(version.id),
                "draftRevision": application.draft_revision,
            },
        )
        return application, version


def _transition_application(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
    event: str,
    allowed_from: set[str],
    target_status: str,
    invalid_message: str,
) -> Application:
    require_organization_action(organization, "applications")
    with transaction.atomic():
        application = _lock_application(
            organization=organization,
            application_id=application_id,
            expected_draft_revision=expected_draft_revision,
        )
        if application.status not in allowed_from:
            raise ValidationError({"application": invalid_message})
        before = {
            "status": application.status,
            "activeVersionId": (
                str(application.active_version_id) if application.active_version_id else None
            ),
            "draftRevision": application.draft_revision,
        }
        application.status = target_status
        application.full_clean()
        application.save()
        append_audit_event(
            organization=organization,
            actor=actor,
            target_type="application",
            target_id=application.id,
            event=event,
            before=before,
            after={
                "status": application.status,
                "activeVersionId": (
                    str(application.active_version_id) if application.active_version_id else None
                ),
                "draftRevision": application.draft_revision,
            },
        )
        return application


def _lock_application(
    *,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
) -> Application:
    application = (
        Application.objects.select_for_update()
        .filter(organization=organization, pk=application_id)
        .first()
    )
    if application is None:
        raise ValidationError({"application": "Application not found."})
    if application.draft_revision != expected_draft_revision:
        raise DraftRevisionConflict()
    return application
