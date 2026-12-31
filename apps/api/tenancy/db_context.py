from __future__ import annotations

from uuid import UUID

from django.db import connection


def _set_config(name: str, value: str) -> None:
    if connection.vendor != "postgresql":
        return
    if not connection.in_atomic_block:
        raise RuntimeError("Tenant database context requires an open transaction.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config(%s, %s, true)", [name, value])


def set_db_user_id(user_id: UUID | str | None) -> None:
    _set_config("app.user_id", str(user_id) if user_id else "")


def set_db_tenant_id(tenant_id: UUID | str | None) -> None:
    from tenancy.scope import remember_validated_tenant

    _set_config("app.tenant_id", str(tenant_id) if tenant_id else "")
    remember_validated_tenant(tenant_id)


def clear_db_tenant_context() -> None:
    if connection.vendor != "postgresql" or not connection.in_atomic_block:
        return
    set_db_user_id(None)
    _set_config("app.tenant_id", "")
