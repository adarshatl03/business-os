from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import OperationalError, connection, transaction

from identity.throttle import RateLimitExceeded, hit_rate_limit

MAX_QUERY_ROWS = 100


class QueryRateLimited(RateLimitExceeded):
    """Safe query throttle. Callers must not include SQL or tenant internals."""


def throttle_query(*, organization_id: UUID, actor_id: UUID) -> None:
    try:
        hit_rate_limit(
            f"query:{organization_id}:{actor_id}",
            limit=settings.QUERY_RATE_LIMIT,
            window_seconds=settings.QUERY_RATE_WINDOW_SECONDS,
        )
    except RateLimitExceeded as exc:
        raise QueryRateLimited(exc.retry_after) from exc


@contextmanager
def query_statement_timeout() -> Iterator[None]:
    timeout_ms = int(settings.QUERY_STATEMENT_TIMEOUT_MS)
    try:
        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT set_config('statement_timeout', %s, true)",
                        [f"{timeout_ms}ms"],
                    )
            yield
    except OperationalError as exc:
        message = str(exc).lower()
        if "statement timeout" in message or "canceling statement" in message:
            raise ValidationError({"query": "Query timed out."}) from exc
        raise
