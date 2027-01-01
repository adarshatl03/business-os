"""Bounded CSV/XLSX import format, mapping and cell parsing rules."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import UTC, datetime
from typing import Any
from uuid import UUID
from xml.etree import ElementTree
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError

from entities.choice_fields import MULTI_CHOICE_TYPES, is_boolean_type, is_choice_family
from entities.date_fields import (
    canonical_datetime,
    is_date_family,
    parse_date_value,
    parse_datetime_value,
    parse_time_value,
)
from entities.numeric_fields import (
    is_numeric_family,
    normalize_numeric_configuration,
    validate_numeric_value,
)
from entities.system_fields import is_system_family
from entities.text_fields import is_text_family
from records.canonical import canonical_field_id

IMPORT_FORMAT_VERSION = 1
SUPPORTED_FORMATS = ("csv", "xlsx")
MAX_IMPORT_BYTES = 10_485_760
MAX_IMPORT_ROWS = 10_000
MAX_IMPORT_COLUMNS = 100
MAX_CELL_CHARS = 20_000
MAX_XLSX_ENTRIES = 64
MAX_XLSX_UNCOMPRESSED_BYTES = 52_428_800
_REJECTED_EXTENSIONS = {".xls", ".xlsm", ".xlsb", ".ods"}
_SSML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_NAIVE_DATETIME = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2})?$")
_TIME_SHORT = re.compile(r"^[0-9]{2}:[0-9]{2}$")
_INTEGER_LITERAL = re.compile(r"^-?(?:0|[1-9][0-9]*)$")
_DECIMAL_LITERAL = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
_TRUE_VALUES = {"true", "yes", "1"}
_FALSE_VALUES = {"false", "no", "0"}
_UNSAFE_ZIP_NAMES = ("vbaproject.bin", "encryptedpackage", "encryptioninfo")


def _invalid(message: str) -> ValidationError:
    return ValidationError({"import": message})


def detect_import_format(filename: str) -> str:
    if not isinstance(filename, str) or not filename.strip():
        raise _invalid("Import filename is required.")
    lowered = filename.strip().lower()
    for extension in _REJECTED_EXTENSIONS:
        if lowered.endswith(extension):
            raise _invalid("This spreadsheet format is not supported.")
    if lowered.endswith(".csv"):
        return "csv"
    if lowered.endswith(".xlsx"):
        return "xlsx"
    raise _invalid("Import files must be CSV or XLSX.")


def _require_size(content: bytes) -> None:
    if not isinstance(content, (bytes, bytearray)):
        raise _invalid("Import content must be bytes.")
    if len(content) < 1:
        raise _invalid("Import file is empty.")
    if len(content) > MAX_IMPORT_BYTES:
        raise _invalid("Import file exceeds the size limit.")


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    if len(text) > MAX_CELL_CHARS:
        raise _invalid("Import cell exceeds the character limit.")
    return text


def parse_csv_table(content: bytes) -> dict[str, Any]:
    _require_size(content)
    try:
        text = bytes(content).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _invalid("CSV files must be UTF-8.") from exc
    reader = csv.reader(io.StringIO(text), delimiter=",", strict=True)
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise _invalid("CSV file is malformed.") from exc
    return _table_from_rows(rows, source_format="csv", encoding="utf-8-sig")


def _safe_xml(payload: bytes) -> ElementTree.Element:
    if b"<!DOCTYPE" in payload or b"<!ENTITY" in payload:
        raise _invalid("XLSX XML must not declare a DTD or entity.")
    try:
        return ElementTree.fromstring(payload)
    except ElementTree.ParseError as exc:
        raise _invalid("XLSX XML is malformed.") from exc


def _zip_member(archive: zipfile.ZipFile, name: str) -> bytes:
    try:
        return archive.read(name)
    except KeyError as exc:
        raise _invalid("XLSX package is missing a required part.") from exc


def _xlsx_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = _safe_xml(_zip_member(archive, "xl/sharedStrings.xml"))
    values: list[str] = []
    for item in root.findall(f"{_SSML}si"):
        texts = [node.text or "" for node in item.iter(f"{_SSML}t")]
        values.append(_cell_text("".join(texts)))
    return values


def _column_index(cell_ref: str) -> int:
    letters = "".join(char for char in cell_ref if char.isalpha())
    if not letters:
        raise _invalid("XLSX cell reference is invalid.")
    index = 0
    for char in letters.upper():
        index = index * 26 + (ord(char) - 64)
    return index - 1


def _xlsx_cell_value(cell: ElementTree.Element, shared: list[str]) -> str:
    if cell.find(f"{_SSML}f") is not None:
        raise _invalid("XLSX formula cells are not supported.")
    cell_type = cell.get("t")
    if cell_type == "inlineStr":
        texts = [node.text or "" for node in cell.iter(f"{_SSML}t")]
        return _cell_text("".join(texts))
    value_node = cell.find(f"{_SSML}v")
    raw = "" if value_node is None or value_node.text is None else value_node.text
    if cell_type == "s":
        try:
            return shared[int(raw)]
        except (ValueError, IndexError) as exc:
            raise _invalid("XLSX shared string index is invalid.") from exc
    if cell_type == "b":
        if raw == "1":
            return "true"
        if raw == "0":
            return "false"
        raise _invalid("XLSX boolean cell is invalid.")
    if cell_type in {None, "n", "str"}:
        return _cell_text(raw)
    raise _invalid("XLSX cell type is not supported.")


def _first_worksheet_path(archive: zipfile.ZipFile) -> str:
    workbook = _safe_xml(_zip_member(archive, "xl/workbook.xml"))
    sheets = workbook.find(f"{_SSML}sheets")
    if sheets is None:
        raise _invalid("XLSX workbook has no sheets.")
    first = sheets.find(f"{_SSML}sheet")
    if first is None:
        raise _invalid("XLSX workbook has no sheets.")
    rel_id = first.get(f"{_REL}id")
    if not rel_id:
        raise _invalid("XLSX sheet relationship is missing.")
    rels = _safe_xml(_zip_member(archive, "xl/_rels/workbook.xml.rels"))
    for rel in rels.findall(f"{_PKG_REL}Relationship"):
        if rel.get("Id") == rel_id:
            target = rel.get("Target") or ""
            if target.startswith("/"):
                path = target.lstrip("/")
            elif target.startswith("xl/"):
                path = target
            else:
                path = f"xl/{target}"
            if ".." in path.split("/"):
                raise _invalid("XLSX sheet path is invalid.")
            return path
    raise _invalid("XLSX sheet relationship is missing.")


def parse_xlsx_table(content: bytes) -> dict[str, Any]:
    _require_size(content)
    try:
        archive = zipfile.ZipFile(io.BytesIO(bytes(content)))
    except zipfile.BadZipFile as exc:
        raise _invalid("XLSX file is malformed.") from exc
    with archive:
        names = archive.namelist()
        if len(names) > MAX_XLSX_ENTRIES:
            raise _invalid("XLSX package has too many parts.")
        uncompressed = 0
        for info in archive.infolist():
            lowered = info.filename.lower()
            if any(token in lowered for token in _UNSAFE_ZIP_NAMES) or lowered.endswith(".bin"):
                raise _invalid("Macro or encrypted workbooks are not supported.")
            uncompressed += info.file_size
            if uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                raise _invalid("XLSX package exceeds the uncompressed size limit.")
        if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
            raise _invalid("XLSX package is missing a required part.")
        shared = _xlsx_shared_strings(archive)
        sheet = _safe_xml(_zip_member(archive, _first_worksheet_path(archive)))
        sheet_data = sheet.find(f"{_SSML}sheetData")
        if sheet_data is None:
            raise _invalid("XLSX worksheet has no data.")
        rows: list[list[str]] = []
        for row in sheet_data.findall(f"{_SSML}row"):
            values: dict[int, str] = {}
            max_index = -1
            for cell in row.findall(f"{_SSML}c"):
                ref = cell.get("r") or ""
                index = _column_index(ref)
                values[index] = _xlsx_cell_value(cell, shared)
                max_index = max(max_index, index)
            width = max_index + 1
            rows.append([values.get(index, "") for index in range(width)])
    return _table_from_rows(rows, source_format="xlsx", encoding=None)


def _table_from_rows(
    rows: list[list[str]],
    *,
    source_format: str,
    encoding: str | None,
) -> dict[str, Any]:
    if not rows:
        raise _invalid("Import file has no header row.")
    headers = [_cell_text(item).strip() for item in rows[0]]
    if not headers or any(header == "" for header in headers):
        raise _invalid("Import headers must be non-empty.")
    if len(headers) > MAX_IMPORT_COLUMNS:
        raise _invalid("Import file exceeds the column limit.")
    if len(set(headers)) != len(headers):
        raise _invalid("Import headers must be unique.")
    data_rows: list[list[str]] = []
    for raw in rows[1:]:
        cells = [_cell_text(item) for item in raw]
        if all(cell.strip() == "" for cell in cells):
            continue
        if len(cells) > len(headers):
            raise _invalid("Import row has more cells than headers.")
        padded = cells + [""] * (len(headers) - len(cells))
        data_rows.append(padded)
        if len(data_rows) > MAX_IMPORT_ROWS:
            raise _invalid("Import file exceeds the row limit.")
    return {
        "formatVersion": IMPORT_FORMAT_VERSION,
        "format": source_format,
        "encoding": encoding,
        "headers": headers,
        "rows": data_rows,
    }


def parse_import_table(filename: str, content: bytes) -> dict[str, Any]:
    source_format = detect_import_format(filename)
    if source_format == "csv":
        return parse_csv_table(content)
    return parse_xlsx_table(content)


def parse_import_mapping(
    document: Any,
    *,
    headers: list[str],
    fields: list[dict[str, Any]],
) -> list[dict[str, str]]:
    if not isinstance(document, dict):
        raise _invalid("Import mapping must be an object.")
    if document.get("formatVersion") != IMPORT_FORMAT_VERSION:
        raise _invalid("Import mapping formatVersion must be 1.")
    if set(document) != {"formatVersion", "columns"}:
        raise _invalid("Import mapping keys are invalid.")
    columns = document.get("columns")
    if not isinstance(columns, list) or not columns:
        raise _invalid("Import mapping must include columns.")
    field_map = {canonical_field_id(field["id"]): field for field in fields}
    mapped_headers: set[str] = set()
    mapped_fields: set[str] = set()
    parsed: list[dict[str, str]] = []
    header_set = set(headers)
    for column in columns:
        if not isinstance(column, dict) or set(column) != {"header", "fieldId"}:
            raise _invalid("Import mapping columns are invalid.")
        header = column.get("header")
        if not isinstance(header, str) or header not in header_set:
            raise _invalid("Import mapping headers must match the file.")
        field_id = canonical_field_id(column.get("fieldId"))
        field = field_map.get(field_id)
        if field is None:
            raise _invalid("Import mapping field IDs must match configured fields.")
        field_type = str(field.get("fieldType") or "")
        if is_system_family(field_type) or field_type == "attachment" or field.get("readOnly"):
            raise _invalid("Import mapping cannot target read-only fields.")
        if header in mapped_headers or field_id in mapped_fields:
            raise _invalid("Import mapping headers and fields must be unique.")
        mapped_headers.add(header)
        mapped_fields.add(field_id)
        parsed.append({"header": header, "fieldId": field_id, "fieldType": field_type})
    if mapped_headers != header_set:
        raise _invalid("Every import header must be mapped.")
    return parsed


def _choice_id(field: dict[str, Any], raw: str) -> str:
    try:
        return str(UUID(raw))
    except ValueError:
        pass
    matches = [
        str(option["id"])
        for option in field.get("options") or []
        if option.get("label") == raw and option.get("status", "active") == "active"
    ]
    if len(matches) != 1:
        raise _invalid("Choice values must be an option UUID or a unique active label.")
    return matches[0]


def parse_import_datetime(value: str, timezone_name: str) -> str:
    if _NAIVE_DATETIME.fullmatch(value):
        try:
            zone = ZoneInfo(timezone_name)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise _invalid("Enter a valid IANA timezone.") from exc
        naive = datetime.fromisoformat(value)
        aware = naive.replace(tzinfo=zone)
        if aware.astimezone(zone).replace(tzinfo=None) != naive:
            raise _invalid("Datetime is not valid in the organization timezone.")
        return canonical_datetime(aware.astimezone(UTC))
    return canonical_datetime(parse_datetime_value(value))


def parse_import_cell(
    field: dict[str, Any],
    raw: str,
    *,
    timezone_name: str,
) -> Any:
    text = raw.strip() if is_text_family(str(field.get("fieldType"))) else raw.strip()
    if text == "":
        return None
    field_type = str(field.get("fieldType") or "")
    raw_configuration = field.get("configuration")
    configuration = raw_configuration if isinstance(raw_configuration, dict) else {}
    if is_text_family(field_type) or field_type in {"lookup", "user"}:
        if field_type in {"lookup", "user"}:
            return canonical_field_id(text)
        return raw if field_type == "multiline" else text
    if field_type == "integer":
        if not _INTEGER_LITERAL.fullmatch(text):
            raise _invalid("Integer values must be whole numbers.")
        value = int(text)
        validate_numeric_value(
            field_type="integer",
            configuration=configuration,
            value=value,
        )
        return value
    if is_numeric_family(field_type):
        if not _DECIMAL_LITERAL.fullmatch(text):
            raise _invalid("Decimal values must be canonical decimal strings.")
        normalized = normalize_numeric_configuration(field_type, configuration)
        return validate_numeric_value(
            field_type=field_type,
            configuration=normalized,
            value=text,
        )
    if field_type == "date":
        parse_date_value(text)
        return text
    if field_type == "time":
        if _TIME_SHORT.fullmatch(text):
            text = f"{text}:00"
        parse_time_value(text)
        return text
    if field_type == "datetime":
        return parse_import_datetime(text, timezone_name)
    if is_boolean_type(field_type):
        lowered = text.lower()
        if lowered in _TRUE_VALUES:
            return True
        if lowered in _FALSE_VALUES:
            return False
        raise _invalid("Boolean values must be true or false.")
    if is_choice_family(field_type):
        if field_type in MULTI_CHOICE_TYPES:
            parts = [part.strip() for part in text.split(";") if part.strip()]
            return [_choice_id(field, part) for part in parts]
        return _choice_id(field, text)
    if is_date_family(field_type):
        raise _invalid("Date values are invalid.")
    raise _invalid("This field type cannot be imported.")
