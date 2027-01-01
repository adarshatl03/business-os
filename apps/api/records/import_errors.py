"""Downloadable import error report. Cells are neutralized before CSV encoding."""

from __future__ import annotations

import csv
import io
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone

from identity.models import User
from records.import_format import MAX_IMPORT_ROWS
from records.import_preview import _validated_mapping, importable_fields
from records.import_validate import validate_import_preview_rows
from records.models import ImportPreview
from records.schema_read import get_published_entity_schema
from records.spreadsheet import neutralize_spreadsheet_cell
from tenancy.models import Membership, Organization

REPORT_FILENAME = "import-errors.csv"


def build_import_error_report(
    *,
    organization: Organization,
    actor: User,
    membership: Membership,
    preview_id: UUID,
) -> tuple[str, bytes]:
    preview = (
        ImportPreview.objects.select_related("entity", "entity__application")
        .filter(
            organization=organization,
            pk=preview_id,
            actor=actor,
            expires_at__gt=timezone.now(),
        )
        .first()
    )
    if preview is None:
        raise ValidationError({"import": "Import preview not found."})
    schema = get_published_entity_schema(
        organization=organization,
        entity_id=preview.entity_id,
        schema_version_id=preview.schema_version_id,
    )
    fields = list(schema.get("fields") or [])
    importable = importable_fields(membership=membership, fields=fields)
    mapping = None
    if isinstance(preview.mapping, dict):
        mapping = _validated_mapping(
            preview.mapping,
            headers=list(preview.headers),
            fields=importable,
        )
    if mapping is None:
        raise ValidationError({"import": "Import mapping is required before the error report."})
    validation = validate_import_preview_rows(
        organization=organization,
        membership=membership,
        preview=preview,
        mapping=mapping,
        fields=fields,
        error_limit=MAX_IMPORT_ROWS,
        duplicate_limit=MAX_IMPORT_ROWS,
    )
    header_index = {header: index for index, header in enumerate(preview.headers)}
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["row", "header", "fieldId", "kind", "message", "value"])
    for error in validation["errors"]:
        header = error.get("header")
        value = ""
        if isinstance(header, str) and header in header_index:
            row_index = int(error["row"]) - 2
            if 0 <= row_index < len(preview.rows):
                value = preview.rows[row_index][header_index[header]]
        writer.writerow(
            [
                neutralize_spreadsheet_cell(error.get("row")),
                neutralize_spreadsheet_cell(header or ""),
                neutralize_spreadsheet_cell(error.get("fieldId") or ""),
                "error",
                neutralize_spreadsheet_cell(error.get("message") or ""),
                neutralize_spreadsheet_cell(value),
            ]
        )
    for duplicate in validation["duplicateCandidates"]:
        header = duplicate.get("header")
        value = ""
        if isinstance(header, str) and header in header_index:
            row_index = int(duplicate["row"]) - 2
            if 0 <= row_index < len(preview.rows):
                value = preview.rows[row_index][header_index[header]]
        kind = str(duplicate.get("kind") or "duplicate")
        message = (
            f"Duplicate of row {duplicate['otherRow']}."
            if kind == "infile" and duplicate.get("otherRow")
            else "This unique value already exists."
        )
        writer.writerow(
            [
                neutralize_spreadsheet_cell(duplicate.get("row")),
                neutralize_spreadsheet_cell(header or ""),
                neutralize_spreadsheet_cell(duplicate.get("fieldId") or ""),
                neutralize_spreadsheet_cell(kind),
                neutralize_spreadsheet_cell(message),
                neutralize_spreadsheet_cell(value),
            ]
        )
    return REPORT_FILENAME, buffer.getvalue().encode("utf-8")


def import_error_report_headers(filename: str) -> dict[str, Any]:
    return {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "X-Content-Type-Options": "nosniff",
    }
