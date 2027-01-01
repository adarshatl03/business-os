"""Spreadsheet cell sanitization for import error reports and later exports."""

from __future__ import annotations

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize_spreadsheet_cell(value: object) -> str:
    text = "" if value is None else str(value)
    candidate = text.lstrip(" ")
    if text.startswith(("\t", "\r")) or candidate.startswith(FORMULA_PREFIXES):
        return f"'{text}"
    return text
