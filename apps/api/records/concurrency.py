from __future__ import annotations

import re

from rest_framework.exceptions import ValidationError
from rest_framework.request import Request

_RECORD_ETAG = re.compile(r'^"record-([1-9][0-9]*)"$')


def record_etag(record_version: int) -> str:
    return f'"record-{record_version}"'


def parse_if_match(value: str) -> int:
    token = value.strip()
    matched = _RECORD_ETAG.fullmatch(token)
    if matched is None:
        raise ValidationError({"If-Match": 'If-Match must be "record-<version>".'})
    return int(matched.group(1))


def resolve_expected_record_version(
    *,
    request: Request,
    body_version: int | None,
) -> int:
    header = request.headers.get("If-Match")
    header_version = parse_if_match(header) if header else None
    if body_version is None and header_version is None:
        raise ValidationError(
            {"expectedRecordVersion": "Provide expectedRecordVersion or If-Match."}
        )
    if body_version is not None and header_version is not None and body_version != header_version:
        raise ValidationError(
            {"expectedRecordVersion": "expectedRecordVersion does not match If-Match."}
        )
    if body_version is not None:
        return body_version
    assert header_version is not None
    return header_version
