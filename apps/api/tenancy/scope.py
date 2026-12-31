from __future__ import annotations

from contextvars import ContextVar
from uuid import UUID

_validated_tenant_id: ContextVar[str] = ContextVar("validated_tenant_id", default="")


def remember_validated_tenant(organization_id: UUID | str | None) -> None:
    _validated_tenant_id.set(str(organization_id) if organization_id else "")


def current_validated_tenant() -> str:
    return _validated_tenant_id.get()


def require_tenant_id(organization_id: UUID | str) -> str:
    value = str(organization_id).strip()
    UUID(value)
    return value


def tenant_cache_key(organization_id: UUID | str, *parts: str) -> str:
    tenant_id = require_tenant_id(organization_id)
    suffix = ":".join(part for part in parts if part)
    return f"tenant:{tenant_id}:{suffix}" if suffix else f"tenant:{tenant_id}"


def tenant_object_key(organization_id: UUID | str, *parts: str) -> str:
    tenant_id = require_tenant_id(organization_id)
    cleaned = [part.strip("/").replace("..", "") for part in parts if part and part.strip("/")]
    if not cleaned:
        raise ValueError("A tenant object key requires a path.")
    return "/".join(["org", tenant_id, *cleaned])


def tenant_job_scope(organization_id: UUID | str) -> dict[str, str]:
    return {"organizationId": require_tenant_id(organization_id)}
