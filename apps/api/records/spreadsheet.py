"""Spreadsheet cell sanitization for import error reports and record exports."""

from __future__ import annotations

import re

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
NUMERIC_CELL = re.compile(r"^-?\d+(?:\.\d+)?$")


def neutralize_spreadsheet_cell(value: object, *, preserve_numeric: bool = False) -> str:
    text = "" if value is None else str(value)
    if preserve_numeric and NUMERIC_CELL.fullmatch(text):
        return text
    candidate = text.lstrip(" ")
    if text.startswith(("\t", "\r")) or candidate.startswith(FORMULA_PREFIXES):
        return f"'{text}"
    return text
