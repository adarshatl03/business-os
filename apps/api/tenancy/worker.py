from __future__ import annotations

from uuid import UUID

from django.db import connection, transaction

from tenancy.models import Organization
from tenancy.testing import bind_tenant


def worker_organization_ids() -> list[UUID]:
    if connection.vendor != "postgresql":
        return []
    with connection.cursor() as cursor:
        cursor.execute("SELECT organization_id FROM tenancy_worker_organization_ids()")
        organization_ids: list[UUID] = []
        for row in cursor.fetchall():
            value = row[0]
            organization_ids.append(value if isinstance(value, UUID) else UUID(str(value)))
        return organization_ids


def load_worker_organization(organization_id: UUID) -> Organization | None:
    with transaction.atomic():
        bind_tenant(organization_id)
        return Organization.objects.filter(pk=organization_id).first()
