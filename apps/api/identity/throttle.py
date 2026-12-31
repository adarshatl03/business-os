from __future__ import annotations

from django.conf import settings
from django.core.cache import cache


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__("Rate limit exceeded.")
        self.retry_after = retry_after


def hit_rate_limit(key: str, *, limit: int, window_seconds: int) -> None:
    cache_key = _cache_key(key)
    if cache.add(cache_key, 1, timeout=window_seconds):
        count = 1
    else:
        try:
            count = cache.incr(cache_key)
        except ValueError:
            cache.set(cache_key, 1, timeout=window_seconds)
            count = 1
    if count > limit:
        raise RateLimitExceeded(window_seconds)


def throttle_register(*, email: str, ip_address: str) -> None:
    hit_rate_limit(
        f"register-ip:{ip_address}",
        limit=settings.IDENTITY_REGISTER_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )
    hit_rate_limit(
        f"register-email:{email}",
        limit=settings.IDENTITY_REGISTER_EMAIL_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def throttle_resend(*, email: str, ip_address: str) -> None:
    hit_rate_limit(
        f"resend-ip:{ip_address}",
        limit=settings.IDENTITY_RESEND_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )
    hit_rate_limit(
        f"resend-email:{email}",
        limit=settings.IDENTITY_RESEND_EMAIL_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def throttle_verify(*, ip_address: str) -> None:
    hit_rate_limit(
        f"verify-ip:{ip_address}",
        limit=settings.IDENTITY_VERIFY_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def throttle_forgot(*, email: str, ip_address: str) -> None:
    hit_rate_limit(
        f"forgot-ip:{ip_address}",
        limit=settings.IDENTITY_FORGOT_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )
    hit_rate_limit(
        f"forgot-email:{email}",
        limit=settings.IDENTITY_FORGOT_EMAIL_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def throttle_mfa(*, ip_address: str) -> None:
    hit_rate_limit(
        f"mfa-ip:{ip_address}",
        limit=settings.IDENTITY_MFA_VERIFY_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def throttle_reset(*, ip_address: str) -> None:
    hit_rate_limit(
        f"reset-ip:{ip_address}",
        limit=settings.IDENTITY_RESET_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def _cache_key(key: str) -> str:
    return f"identity-throttle:{key}"


def current_rate_count(key: str) -> int:
    value = cache.get(_cache_key(key), 0)
    try:
        return int(value)
    except TypeError, ValueError:
        return 0


def throttle_login(*, email: str, ip_address: str) -> None:
    hit_rate_limit(
        f"login-ip:{ip_address}",
        limit=settings.IDENTITY_LOGIN_IP_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )
    if current_rate_count(f"login-fail-email:{email}") >= settings.IDENTITY_LOGIN_EMAIL_LIMIT:
        raise RateLimitExceeded(settings.IDENTITY_THROTTLE_WINDOW_SECONDS)


def record_login_failure(*, email: str) -> None:
    hit_rate_limit(
        f"login-fail-email:{email}",
        limit=settings.IDENTITY_LOGIN_EMAIL_LIMIT,
        window_seconds=settings.IDENTITY_THROTTLE_WINDOW_SECONDS,
    )


def clear_login_failures(*, email: str) -> None:
    cache.delete(_cache_key(f"login-fail-email:{email}"))
