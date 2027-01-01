from __future__ import annotations

from pathlib import PurePosixPath

from files.validation import ALLOWED_UPLOAD_TYPES

SAFE_DOWNLOAD_TYPES = frozenset(ALLOWED_UPLOAD_TYPES.values())
FALLBACK_CONTENT_TYPE = "application/octet-stream"


def safe_download_content_type(content_type: str) -> str:
    declared = content_type.strip().lower()
    if declared in SAFE_DOWNLOAD_TYPES:
        return declared
    return FALLBACK_CONTENT_TYPE


def safe_download_filename(filename: str, *, fallback: str) -> str:
    raw = filename.strip().replace("\\", "/")
    name = PurePosixPath(raw).name.strip()
    cleaned = name.replace('"', "").replace("\r", "").replace("\n", "").replace(";", "").strip()
    if not cleaned or cleaned in {".", ".."}:
        return fallback
    return cleaned[:255]


def content_disposition_attachment(filename: str, *, fallback: str) -> str:
    safe_name = safe_download_filename(filename, fallback=fallback)
    return f'attachment; filename="{safe_name}"'
