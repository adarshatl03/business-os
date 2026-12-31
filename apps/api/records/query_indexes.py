from __future__ import annotations

from uuid import UUID

from django.db import connection

from entities.models import EntityField


def sync_field_query_indexes(field: EntityField) -> None:
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cursor:
        cursor.execute("SELECT records_sync_field_query_indexes(%s)", [str(field.id)])


def field_query_index_names(field_id: UUID) -> dict[str, str]:
    hex_id = field_id.hex
    return {
        "eq": f"r_qe_{hex_id}",
        "text": f"r_qt_{hex_id}",
        "integer": f"r_qi_{hex_id}",
        "numeric": f"r_qn_{hex_id}",
        "trgm": f"r_qg_{hex_id}",
    }
