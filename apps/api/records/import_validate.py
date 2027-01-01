"""Authoritative import row validation. Preview never writes records."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from policy.field_masks import reject_unwritable_keys, scrub_invisible_field_errors
from records.canonical import canonical_field_id
from records.import_format import parse_import_cell
from records.models import ImportPreview, RecordUniqueValue
from records.unique import canonical_unique_reservation
from records.validation import load_record_definitions, validate_record_write
from records.writes import apply_create_defaults
from tenancy.models import Membership, Organization

ERROR_REPORT_LIMIT = 100
DUPLICATE_REPORT_LIMIT = 100


def _error_text(exc: ValidationError) -> str:
    if hasattr(exc, "message_dict"):
        for messages in exc.message_dict.values():
            if isinstance(messages, list) and messages:
                return str(messages[0])
            if messages:
                return str(messages)
    if exc.messages:
        return str(exc.messages[0])
    return "This field value is invalid."


def _header_for_field(mapping: dict[str, Any], field_id: str) -> str | None:
    for column in mapping.get("columns") or []:
        if str(column.get("fieldId")) == field_id:
            return str(column.get("header"))
    return None


def validate_import_preview_rows(
    *,
    organization: Organization,
    membership: Membership,
    preview: ImportPreview,
    mapping: dict[str, Any],
    fields: list[dict[str, Any]],
    error_limit: int = ERROR_REPORT_LIMIT,
    duplicate_limit: int = DUPLICATE_REPORT_LIMIT,
) -> dict[str, Any]:
    field_by_id = {
        canonical_field_id(field.get("id")): field
        for field in fields
        if isinstance(field, dict) and field.get("id")
    }
    header_index = {header: index for index, header in enumerate(preview.headers)}
    definitions = load_record_definitions(
        organization=organization,
        entity=preview.entity,
        schema_version=preview.schema_version,
    )
    errors: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    seen_unique: dict[tuple[str, str], int] = {}
    valid_rows = 0
    invalid_rows = 0
    timezone_name = organization.timezone or "UTC"

    for offset, row in enumerate(preview.rows):
        spreadsheet_row = offset + 2
        payload: dict[str, Any] = {}
        row_failed = False
        for column in mapping.get("columns") or []:
            header = str(column["header"])
            field_id = canonical_field_id(column["fieldId"])
            field = field_by_id.get(field_id) or {"id": field_id, "fieldType": ""}
            raw = row[header_index[header]] if header in header_index else ""
            try:
                parsed = parse_import_cell(field, raw, timezone_name=timezone_name)
            except ValidationError as exc:
                row_failed = True
                if len(errors) < error_limit:
                    errors.append(
                        {
                            "row": spreadsheet_row,
                            "header": header,
                            "fieldId": field_id,
                            "message": _error_text(exc),
                        }
                    )
                continue
            if parsed is None:
                continue
            payload[field_id] = parsed
        canonical = None
        if not row_failed:
            try:
                reject_unwritable_keys(
                    membership=membership,
                    payload=payload,
                    container="data",
                )
                defaulted = apply_create_defaults(
                    organization=organization,
                    entity=preview.entity,
                    schema_version=preview.schema_version,
                    payload=payload,
                )
                canonical = validate_record_write(
                    organization=organization,
                    entity=preview.entity,
                    schema_version=preview.schema_version,
                    payload=defaulted,
                )
            except ValidationError as exc:
                row_failed = True
                message_dict = getattr(exc, "message_dict", {"non_field_errors": exc.messages})
                scrubbed = scrub_invisible_field_errors(
                    membership=membership,
                    errors=message_dict,
                )
                for key, value in scrubbed.items():
                    if len(errors) >= error_limit:
                        break
                    message = value[0] if isinstance(value, list) and value else str(value)
                    field_id = None
                    header = None
                    try:
                        field_id = canonical_field_id(key)
                        header = _header_for_field(mapping, field_id)
                    except ValidationError:
                        field_id = None
                    errors.append(
                        {
                            "row": spreadsheet_row,
                            "header": header,
                            "fieldId": field_id,
                            "message": str(message),
                        }
                    )
        if row_failed or canonical is None:
            invalid_rows += 1
            continue
        valid_rows += 1
        for field_id, definition in definitions.items():
            if not definition.get("unique") or field_id not in canonical:
                continue
            reserved = canonical_unique_reservation(
                field_type=str(definition["type"]),
                value=canonical[field_id],
            )
            if reserved is None:
                continue
            key = (field_id, reserved)
            header = _header_for_field(mapping, field_id)
            previous_row = seen_unique.get(key)
            if previous_row is not None:
                if len(duplicates) < duplicate_limit:
                    duplicates.append(
                        {
                            "row": spreadsheet_row,
                            "header": header,
                            "fieldId": field_id,
                            "kind": "infile",
                            "otherRow": previous_row,
                        }
                    )
            else:
                seen_unique[key] = spreadsheet_row
            exists = RecordUniqueValue.objects.filter(
                organization=organization,
                entity=preview.entity,
                field_id=field_id,
                canonical_value=reserved,
            ).exists()
            if exists and len(duplicates) < duplicate_limit:
                duplicates.append(
                    {
                        "row": spreadsheet_row,
                        "header": header,
                        "fieldId": field_id,
                        "kind": "existing",
                    }
                )
    return {
        "validRowCount": valid_rows,
        "invalidRowCount": invalid_rows,
        "errorCount": len(errors),
        "errors": errors,
        "errorsTruncated": invalid_rows > 0 and len(errors) >= error_limit,
        "duplicateCandidateCount": len(duplicates),
        "duplicateCandidates": duplicates,
        "recordsCommitted": False,
    }
