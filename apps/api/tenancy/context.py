from __future__ import annotations

from uuid import UUID

from django.http import HttpRequest
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.request import Request

from tenancy.access import get_visible_organization
from tenancy.models import Membership, Organization

SESSION_ORGANIZATION_KEY = "active_organization_id"


class TenantContextInvalid(ValidationError):
    default_code = "TENANT_CONTEXT_INVALID"
    default_detail = "The organization selector is invalid."


def _parse_organization_id(raw_value: str) -> UUID:
    try:
        return UUID(str(raw_value))
    except (TypeError, ValueError) as exc:
        raise TenantContextInvalid({"organizationId": "Enter a valid organization ID."}) from exc


def set_active_organization(request: HttpRequest | Request, organization: Organization) -> None:
    request.session[SESSION_ORGANIZATION_KEY] = str(organization.id)
    request.session.modified = True


def clear_active_organization(request: HttpRequest | Request) -> None:
    if SESSION_ORGANIZATION_KEY in request.session:
        del request.session[SESSION_ORGANIZATION_KEY]
        request.session.modified = True


def resolve_active_organization(
    request: HttpRequest | Request,
    *,
    path_organization_id: UUID | None = None,
) -> tuple[Organization, Membership]:
    actor = request.user
    if not actor.is_authenticated or not actor.is_active:
        raise NotFound("Organization not found.")

    header_value = request.headers.get("X-Organization-Id")
    header_id = _parse_organization_id(header_value) if header_value else None
    session_value = request.session.get(SESSION_ORGANIZATION_KEY)
    session_id = _parse_organization_id(session_value) if session_value else None

    selected = path_organization_id or header_id or session_id
    if selected is None:
        raise TenantContextInvalid({"organizationId": "Select an organization."})
    if path_organization_id and header_id and path_organization_id != header_id:
        raise TenantContextInvalid({"organizationId": "Organization selectors must match."})
    if path_organization_id and session_id and path_organization_id != session_id:
        raise TenantContextInvalid({"organizationId": "Organization selectors must match."})
    if header_id and session_id and header_id != session_id:
        raise TenantContextInvalid({"organizationId": "Organization selectors must match."})

    try:
        organization, membership = get_visible_organization(
            actor=actor,
            organization_id=selected,
        )
    except NotFound:
        if session_id == selected:
            clear_active_organization(request)
        raise
    return organization, membership
