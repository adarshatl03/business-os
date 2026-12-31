from __future__ import annotations

from rest_framework.exceptions import PermissionDenied

from tenancy.models import Organization

READ_STATUSES = {
    Organization.Status.ACTIVE,
    Organization.Status.SUSPENDED,
    Organization.Status.CLOSING,
}
WRITE_STATUSES = {Organization.Status.ACTIVE}

PERMITTED_ACTIONS = {
    Organization.Status.ACTIVE: {
        "read",
        "switch",
        "settings",
        "members",
        "invite",
        "transfer",
        "close",
        "export",
        "applications",
        "records",
    },
    Organization.Status.SUSPENDED: {"read", "switch", "export"},
    Organization.Status.CLOSING: {
        "read",
        "switch",
        "reopen",
        "export",
        "request_deletion",
    },
    Organization.Status.DELETED: set(),
}


def organization_allows(organization: Organization, action: str) -> bool:
    return action in PERMITTED_ACTIONS.get(organization.status, set())


def require_organization_action(organization: Organization, action: str) -> None:
    if organization.status == Organization.Status.DELETED:
        raise PermissionDenied("Organization not found.")
    if not organization_allows(organization, action):
        raise PermissionDenied("This organization does not allow that action.")
