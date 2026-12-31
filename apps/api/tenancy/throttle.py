from __future__ import annotations

from django.conf import settings

from identity.throttle import hit_rate_limit


def throttle_invite(*, organization_id: str, email: str, ip_address: str) -> None:
    from tenancy.scope import tenant_cache_key

    hit_rate_limit(
        tenant_cache_key(organization_id, "invite-ip", ip_address),
        limit=settings.TENANCY_INVITE_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )
    hit_rate_limit(
        tenant_cache_key(organization_id, "invite-email", email),
        limit=settings.TENANCY_INVITE_EMAIL_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def throttle_invite_accept(*, ip_address: str) -> None:
    hit_rate_limit(
        f"invite-accept-ip:{ip_address}",
        limit=settings.TENANCY_INVITE_ACCEPT_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def throttle_owner_transfer(*, organization_id: str, user_id: str, ip_address: str) -> None:
    from tenancy.scope import tenant_cache_key

    hit_rate_limit(
        tenant_cache_key(organization_id, "owner-transfer-ip", ip_address),
        limit=settings.TENANCY_OWNER_TRANSFER_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )
    hit_rate_limit(
        tenant_cache_key(organization_id, "owner-transfer-user", user_id),
        limit=settings.TENANCY_OWNER_TRANSFER_USER_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )
