from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError

NUMERIC_FAMILY = ("integer", "decimal", "currency", "percentage")
INTEGER_CONFIG_KEYS = {"minValue", "maxValue"}
DECIMAL_CONFIG_KEYS = {"precision", "scale", "minValue", "maxValue"}
CURRENCY_CONFIG_KEYS = {"currency", "precision", "scale", "minValue", "maxValue"}
PERCENTAGE_CONFIG_KEYS = {"precision", "scale", "minValue", "maxValue"}
SAFE_INTEGER_MIN = -(2**53 - 1)
SAFE_INTEGER_MAX = 2**53 - 1
MAX_PRECISION = 38
DEFAULT_PRECISION = 18
DEFAULT_SCALE = 2
DEFAULT_PERCENTAGE_PRECISION = 7
DEFAULT_CURRENCY = "INR"
_CURRENCY_CODE = re.compile(r"^[A-Z]{3}$")
_DECIMAL_LITERAL = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")


def is_numeric_family(field_type: str) -> bool:
    return field_type in NUMERIC_FAMILY


def _config_keys(field_type: str) -> set[str]:
    if field_type == "integer":
        return INTEGER_CONFIG_KEYS
    if field_type == "currency":
        return CURRENCY_CONFIG_KEYS
    if field_type == "percentage":
        return PERCENTAGE_CONFIG_KEYS
    return DECIMAL_CONFIG_KEYS


def _require_int(value: Any, message: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError({"configuration": message})
    return value


def _parse_decimal_literal(value: Any, *, error_key: str) -> Decimal:
    if not isinstance(value, str) or not _DECIMAL_LITERAL.fullmatch(value):
        raise ValidationError({error_key: "Decimal values must be canonical decimal strings."})
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise ValidationError(
            {error_key: "Decimal values must be canonical decimal strings."}
        ) from exc


def _canonical_decimal(value: Decimal, scale: int) -> str:
    quantized = value.quantize(Decimal("1").scaleb(-scale))
    if quantized == 0:
        quantized = abs(quantized)
    return format(quantized, f".{scale}f")


def _digit_budget_ok(canonical: str, precision: int, scale: int) -> bool:
    integer_part = canonical[1:] if canonical.startswith("-") else canonical
    integer_digits = integer_part.split(".", 1)[0].lstrip("0") or "0"
    return len(integer_digits) + scale <= precision


def normalize_numeric_configuration(field_type: str, configuration: Any) -> dict[str, Any]:
    if not is_numeric_family(field_type):
        raise ValidationError({"field_type": "Numeric-family validation requires a numeric type."})
    if configuration in (None, ""):
        configuration = {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    unknown = sorted(set(configuration) - _config_keys(field_type))
    if unknown:
        raise ValidationError(
            {"configuration": "Numeric fields only accept the keys defined for that type."}
        )
    if field_type == "integer":
        return _normalize_integer_configuration(configuration)
    return _normalize_decimal_configuration(field_type, configuration)


def _normalize_integer_configuration(configuration: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    min_value = configuration.get("minValue")
    max_value = configuration.get("maxValue")
    if min_value is not None:
        min_value = _require_int(min_value, "minValue must be an integer.")
        if min_value < SAFE_INTEGER_MIN or min_value > SAFE_INTEGER_MAX:
            raise ValidationError({"configuration": "minValue is outside the safe integer range."})
        normalized["minValue"] = min_value
    if max_value is not None:
        max_value = _require_int(max_value, "maxValue must be an integer.")
        if max_value < SAFE_INTEGER_MIN or max_value > SAFE_INTEGER_MAX:
            raise ValidationError({"configuration": "maxValue is outside the safe integer range."})
        normalized["maxValue"] = max_value
    if min_value is not None and max_value is not None and min_value > max_value:
        raise ValidationError({"configuration": "minValue cannot exceed maxValue."})
    return normalized


def _normalize_decimal_configuration(
    field_type: str, configuration: dict[str, Any]
) -> dict[str, Any]:
    default_precision = (
        DEFAULT_PERCENTAGE_PRECISION if field_type == "percentage" else DEFAULT_PRECISION
    )
    precision = configuration.get("precision", default_precision)
    scale = configuration.get("scale", DEFAULT_SCALE)
    precision = _require_int(precision, "precision must be an integer.")
    scale = _require_int(scale, "scale must be an integer.")
    if precision < 1 or precision > MAX_PRECISION:
        raise ValidationError({"configuration": "precision must be between 1 and 38."})
    if scale < 0 or scale > precision:
        raise ValidationError({"configuration": "scale must be between 0 and precision."})
    normalized: dict[str, Any] = {"precision": precision, "scale": scale}
    if field_type == "currency":
        currency = configuration.get("currency", DEFAULT_CURRENCY)
        if not isinstance(currency, str) or not _CURRENCY_CODE.fullmatch(currency):
            raise ValidationError({"configuration": "currency must be a 3-letter uppercase code."})
        normalized["currency"] = currency
    min_value = configuration.get("minValue")
    max_value = configuration.get("maxValue")
    if min_value is not None:
        min_value = _canonicalize_decimal_bound(min_value, precision, scale, "minValue")
        normalized["minValue"] = min_value
    if max_value is not None:
        max_value = _canonicalize_decimal_bound(max_value, precision, scale, "maxValue")
        normalized["maxValue"] = max_value
    if min_value is not None and max_value is not None and Decimal(min_value) > Decimal(max_value):
        raise ValidationError({"configuration": "minValue cannot exceed maxValue."})
    return normalized


def _canonicalize_decimal_bound(value: Any, precision: int, scale: int, name: str) -> str:
    parsed = _parse_decimal_literal(value, error_key="configuration")
    if parsed.as_tuple().exponent < -scale:
        raise ValidationError({"configuration": f"{name} exceeds the configured scale."})
    canonical = _canonical_decimal(parsed, scale)
    if not _digit_budget_ok(canonical, precision, scale):
        raise ValidationError({"configuration": f"{name} exceeds the configured precision."})
    return canonical


def validate_integer_value(
    *,
    configuration: dict[str, Any],
    value: Any,
    required: bool = False,
) -> int | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError({"value": "Integer values must be JSON integers."})
    if value < SAFE_INTEGER_MIN or value > SAFE_INTEGER_MAX:
        raise ValidationError({"value": "Integer value is outside the safe integer range."})
    min_value = configuration.get("minValue")
    max_value = configuration.get("maxValue")
    if min_value is not None and value < min_value:
        raise ValidationError({"value": "Integer value is below the configured minimum."})
    if max_value is not None and value > max_value:
        raise ValidationError({"value": "Integer value is above the configured maximum."})
    return value


def validate_decimal_value(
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
    parsed = _parse_decimal_literal(value, error_key="value")
    scale = configuration["scale"]
    precision = configuration["precision"]
    exponent = parsed.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -scale:
        raise ValidationError({"value": "Decimal value exceeds the configured scale."})
    canonical = _canonical_decimal(parsed, scale)
    if not _digit_budget_ok(canonical, precision, scale):
        raise ValidationError({"value": "Decimal value exceeds the configured precision."})
    amount = Decimal(canonical)
    min_value = configuration.get("minValue")
    max_value = configuration.get("maxValue")
    if min_value is not None and amount < Decimal(min_value):
        raise ValidationError({"value": "Decimal value is below the configured minimum."})
    if max_value is not None and amount > Decimal(max_value):
        raise ValidationError({"value": "Decimal value is above the configured maximum."})
    if field_type not in {"decimal", "currency", "percentage"}:
        raise ValidationError({"field_type": "Decimal validation requires a decimal type."})
    return canonical


def validate_numeric_value(
    *,
    field_type: str,
    configuration: dict[str, Any],
    value: Any,
    required: bool = False,
) -> int | str | None:
    if field_type == "integer":
        return validate_integer_value(
            configuration=configuration,
            value=value,
            required=required,
        )
    return validate_decimal_value(
        field_type=field_type,
        configuration=configuration,
        value=value,
        required=required,
    )


def decimal_from_canonical(value: Any) -> Decimal:
    return _parse_decimal_literal(value, error_key="value")


def calculate_decimal(
    *,
    field_type: str,
    configuration: dict[str, Any],
    operator: str,
    left: Any,
    right: Any,
) -> str:
    if field_type not in {"decimal", "currency", "percentage"}:
        raise ValidationError({"field_type": "Decimal calculation requires a decimal type."})
    left_amount = Decimal(
        validate_decimal_value(
            field_type=field_type,
            configuration=configuration,
            value=left,
            required=True,
        )
        or "0"
    )
    right_amount = Decimal(
        validate_decimal_value(
            field_type=field_type,
            configuration=configuration,
            value=right,
            required=True,
        )
        or "0"
    )
    if operator == "add":
        result = left_amount + right_amount
    elif operator == "subtract":
        result = left_amount - right_amount
    elif operator == "multiply":
        result = left_amount * right_amount
    else:
        raise ValidationError({"operator": "Enter add, subtract or multiply."})
    return (
        validate_decimal_value(
            field_type=field_type,
            configuration=configuration,
            value=format(result, "f"),
            required=True,
        )
        or "0"
    )


def validate_numeric_field_definition(
    *,
    field_type: str,
    configuration: Any,
    default_value: Any,
    required: bool,
) -> dict[str, Any]:
    normalized = normalize_numeric_configuration(field_type, configuration)
    if default_value is not None:
        validate_numeric_value(
            field_type=field_type,
            configuration=normalized,
            value=default_value,
            required=required,
        )
    return normalized
