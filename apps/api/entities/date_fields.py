from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError

DATE_FAMILY = ("date", "time", "datetime")
DATE_CONFIG_KEYS = {"minDate", "maxDate"}
TIME_CONFIG_KEYS = {"minTime", "maxTime"}
DATETIME_CONFIG_KEYS = {"minDateTime", "maxDateTime"}
_DATE_LITERAL = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_TIME_LITERAL = re.compile(r"^[0-9]{2}:[0-9]{2}:[0-9]{2}$")
_DATETIME_LITERAL = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})$"
)


def is_date_family(field_type: str) -> bool:
    return field_type in DATE_FAMILY


def _config_keys(field_type: str) -> set[str]:
    if field_type == "time":
        return TIME_CONFIG_KEYS
    if field_type == "datetime":
        return DATETIME_CONFIG_KEYS
    return DATE_CONFIG_KEYS


def parse_date_value(value: Any) -> date:
    if not isinstance(value, str) or not _DATE_LITERAL.fullmatch(value):
        raise ValidationError({"value": "Date values must be YYYY-MM-DD strings."})
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError({"value": "Enter a valid calendar date."}) from exc


def parse_time_value(value: Any) -> time:
    if not isinstance(value, str) or not _TIME_LITERAL.fullmatch(value):
        raise ValidationError({"value": "Time values must be HH:MM:SS strings."})
    try:
        parsed = time.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError({"value": "Enter a valid time of day."}) from exc
    if parsed.tzinfo is not None or parsed.microsecond:
        raise ValidationError({"value": "Time values must be HH:MM:SS strings."})
    return parsed


def parse_datetime_value(value: Any) -> datetime:
    if not isinstance(value, str) or not _DATETIME_LITERAL.fullmatch(value):
        raise ValidationError(
            {"value": "Datetime values must be RFC 3339 strings with a timezone."}
        )
    normalized = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValidationError({"value": "Enter a valid datetime."}) from exc
    if parsed.tzinfo is None:
        raise ValidationError(
            {"value": "Datetime values must be RFC 3339 strings with a timezone."}
        )
    return parsed.astimezone(UTC)


def canonical_datetime(value: datetime) -> str:
    utc_value = value.astimezone(UTC)
    if utc_value.microsecond:
        return utc_value.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return utc_value.strftime("%Y-%m-%dT%H:%M:%SZ")


def display_datetime_in_timezone(value: str, timezone_name: str) -> str:
    instant = parse_datetime_value(value)
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationError({"timezone": "Enter a valid IANA timezone."}) from exc
    local = instant.astimezone(zone)
    offset = local.utcoffset() or timedelta(0)
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    hours, minutes = divmod(abs(total_minutes), 60)
    stamp = local.strftime("%Y-%m-%dT%H:%M:%S")
    if local.microsecond:
        stamp = local.strftime("%Y-%m-%dT%H:%M:%S.%f")
    return f"{stamp}{sign}{hours:02d}:{minutes:02d}"


def normalize_date_configuration(field_type: str, configuration: Any) -> dict[str, Any]:
    if not is_date_family(field_type):
        raise ValidationError({"field_type": "Date-family validation requires a date type."})
    if configuration in (None, ""):
        configuration = {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    unknown = sorted(set(configuration) - _config_keys(field_type))
    if unknown:
        raise ValidationError(
            {"configuration": "Date fields only accept the keys defined for that type."}
        )
    if field_type == "date":
        return _normalize_bounds(configuration, "minDate", "maxDate", parse_date_value)
    if field_type == "time":
        return _normalize_bounds(configuration, "minTime", "maxTime", parse_time_value)
    return _normalize_datetime_bounds(configuration)


def _normalize_bounds(
    configuration: dict[str, Any],
    min_key: str,
    max_key: str,
    parser: Callable[[Any], date | time],
) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    min_value = configuration.get(min_key)
    max_value = configuration.get(max_key)
    if min_value is not None:
        try:
            parsed_min = parser(min_value)
        except ValidationError as exc:
            raise ValidationError({"configuration": f"{min_key} is invalid."}) from exc
        normalized[min_key] = parsed_min.isoformat()
    if max_value is not None:
        try:
            parsed_max = parser(max_value)
        except ValidationError as exc:
            raise ValidationError({"configuration": f"{max_key} is invalid."}) from exc
        normalized[max_key] = parsed_max.isoformat()
    if min_key in normalized and max_key in normalized:
        if parser(normalized[min_key]) > parser(normalized[max_key]):
            raise ValidationError({"configuration": f"{min_key} cannot exceed {max_key}."})
    return normalized


def _normalize_datetime_bounds(configuration: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    min_value = configuration.get("minDateTime")
    max_value = configuration.get("maxDateTime")
    if min_value is not None:
        try:
            normalized["minDateTime"] = canonical_datetime(parse_datetime_value(min_value))
        except ValidationError as exc:
            raise ValidationError({"configuration": "minDateTime is invalid."}) from exc
    if max_value is not None:
        try:
            normalized["maxDateTime"] = canonical_datetime(parse_datetime_value(max_value))
        except ValidationError as exc:
            raise ValidationError({"configuration": "maxDateTime is invalid."}) from exc
    if "minDateTime" in normalized and "maxDateTime" in normalized:
        if parse_datetime_value(normalized["minDateTime"]) > parse_datetime_value(
            normalized["maxDateTime"]
        ):
            raise ValidationError({"configuration": "minDateTime cannot exceed maxDateTime."})
    return normalized


def validate_date_family_value(
    *,
    field_type: str,
    configuration: dict[str, Any],
    value: Any,
    required: bool = False,
) -> str | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    if field_type == "date":
        parsed = parse_date_value(value)
        canonical = parsed.isoformat()
        min_value = configuration.get("minDate")
        max_value = configuration.get("maxDate")
        if min_value is not None and parsed < parse_date_value(min_value):
            raise ValidationError({"value": "Date value is below the configured minimum."})
        if max_value is not None and parsed > parse_date_value(max_value):
            raise ValidationError({"value": "Date value is above the configured maximum."})
        return canonical
    if field_type == "time":
        parsed = parse_time_value(value)
        canonical = parsed.isoformat()
        min_value = configuration.get("minTime")
        max_value = configuration.get("maxTime")
        if min_value is not None and parsed < parse_time_value(min_value):
            raise ValidationError({"value": "Time value is below the configured minimum."})
        if max_value is not None and parsed > parse_time_value(max_value):
            raise ValidationError({"value": "Time value is above the configured maximum."})
        return canonical
    parsed = parse_datetime_value(value)
    canonical = canonical_datetime(parsed)
    min_value = configuration.get("minDateTime")
    max_value = configuration.get("maxDateTime")
    if min_value is not None and parsed < parse_datetime_value(min_value):
        raise ValidationError({"value": "Datetime value is below the configured minimum."})
    if max_value is not None and parsed > parse_datetime_value(max_value):
        raise ValidationError({"value": "Datetime value is above the configured maximum."})
    return canonical


def validate_date_field_definition(
    *,
    field_type: str,
    configuration: Any,
    default_value: Any,
    required: bool,
) -> dict[str, Any]:
    normalized = normalize_date_configuration(field_type, configuration)
    if default_value is not None:
        validate_date_family_value(
            field_type=field_type,
            configuration=normalized,
            value=default_value,
            required=required,
        )
    return normalized
