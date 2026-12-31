from __future__ import annotations

from uuid import UUID

from tenancy.db_context import set_db_tenant_id, set_db_user_id
from tenancy.models import Organization


def bind_tenant(organization: Organization | UUID | str) -> None:
    tenant_id = organization.id if isinstance(organization, Organization) else organization
    set_db_tenant_id(tenant_id)


def bind_user(user_id: UUID | str) -> None:
    set_db_user_id(user_id)


def create_organization(**kwargs) -> Organization:  # type: ignore[no-untyped-def]
    organization = Organization(**kwargs)
    bind_tenant(organization)
    organization.save()
    return organization
