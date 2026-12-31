from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from applications.exceptions import DraftRevisionConflict
from applications.models import Application, ApplicationVersion
from audit.services import append_audit_event
from identity.models import User
from tenancy.exceptions import UniqueConflict
from tenancy.lifecycle import require_organization_action
from tenancy.models import Organization, Workspace
from tenancy.slugs import SLUG_MAX_LENGTH, normalize_slug


def _default_workspace(organization: Organization) -> Workspace:
    workspace = Workspace.objects.filter(organization=organization, is_default=True).first()
    if workspace is None:
        raise ValidationError({"workspace": "Default workspace is missing."})
    return workspace


def _slug_from_name(name: str) -> str:
    raw = "".join(
        ch.lower() if ("a" <= ch.lower() <= "z" or "0" <= ch <= "9") else "-" for ch in name.strip()
    )
    collapsed = "-".join(part for part in raw.split("-") if part)
    truncated = collapsed[:SLUG_MAX_LENGTH].rstrip("-")
    return normalize_slug(truncated or "application")


def _ensure_unique_slug(*, organization: Organization, slug: str) -> None:
    if Application.objects.filter(organization=organization, slug=slug).exists():
        raise UniqueConflict("An application with this slug already exists.")


def list_applications(*, organization: Organization) -> list[Application]:
    return list(Application.objects.filter(organization=organization).order_by("name", "id"))


def get_application(*, organization: Organization, application_id: UUID) -> Application:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    return application


def list_application_versions(
    *,
    organization: Organization,
    application_id: UUID,
) -> tuple[Application, list[ApplicationVersion]]:
    application = get_application(organization=organization, application_id=application_id)
    versions = list(
        ApplicationVersion.objects.filter(
            organization=organization,
            application=application,
        ).order_by("-sequence", "-published_at", "id")
    )
    return application, versions


def create_application(
    *,
    actor: User,
    organization: Organization,
    name: str,
    slug: str | None = None,
    description: str = "",
    icon: str = "",
) -> Application:
    require_organization_action(organization, "applications")
    resolved_slug = normalize_slug(slug) if slug else _slug_from_name(name)
    _ensure_unique_slug(organization=organization, slug=resolved_slug)
    application = Application(
        organization=organization,
        workspace=_default_workspace(organization),
        name=name,
        slug=resolved_slug,
        description=description,
        icon=icon,
        status=Application.Status.DRAFT,
        draft_revision=1,
    )
    application.full_clean()
    try:
        with transaction.atomic():
            application.save()
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="application",
                target_id=application.id,
                event="application.create",
                after={
                    "name": application.name,
                    "slug": application.slug,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("An application with this slug already exists.") from exc
    return application


def update_application(
    *,
    actor: User,
    organization: Organization,
    application_id: UUID,
    expected_draft_revision: int,
    name: str | None = None,
    description: str | None = None,
    icon: str | None = None,
) -> Application:
    require_organization_action(organization, "applications")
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
            if name is None and description is None and icon is None:
                raise ValidationError(
                    {"non_field_errors": "Provide a name, description or icon to update."}
                )
            before = {
                "name": application.name,
                "description": application.description,
                "icon": application.icon,
                "draftRevision": application.draft_revision,
            }
            if name is not None:
                application.name = name
            if description is not None:
                application.description = description
            if icon is not None:
                application.icon = icon
            application.draft_revision += 1
            application.full_clean()
            application.save()
            append_audit_event(
                organization=organization,
                actor=actor,
                target_type="application",
                target_id=application.id,
                event="application.update",
                before=before,
                after={
                    "name": application.name,
                    "description": application.description,
                    "icon": application.icon,
                    "draftRevision": application.draft_revision,
                },
            )
    except IntegrityError as exc:
        raise UniqueConflict("An application with this slug already exists.") from exc
    return application
