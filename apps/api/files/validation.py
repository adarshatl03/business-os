from __future__ import annotations

from pathlib import PurePosixPath

from django.core.exceptions import ValidationError

ALLOWED_UPLOAD_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def normalize_upload_filename(filename: str) -> str:
    raw = filename.strip().replace("\\", "/")
    name = PurePosixPath(raw).name.strip()
    if not name or name in {".", ".."} or "/" in filename or "\\" in filename:
        raise ValidationError({"filename": "Enter a file name without a path."})
    if len(name) > 255:
        raise ValidationError({"filename": "Enter a shorter file name."})
    return name


def validate_upload_declaration(
    *,
    filename: str,
    content_type: str,
    size_bytes: int,
    max_upload_bytes: int,
) -> tuple[str, str]:
    safe_name = normalize_upload_filename(filename)
    suffix = PurePosixPath(safe_name).suffix.lower()
    expected_type = ALLOWED_UPLOAD_TYPES.get(suffix)
    declared_type = content_type.strip().lower()
    if expected_type is None:
        raise ValidationError({"filename": "This file type is not allowed."})
    if declared_type != expected_type:
        raise ValidationError({"contentType": "The file type does not match the file name."})
    if size_bytes < 1:
        raise ValidationError({"sizeBytes": "Enter a positive file size."})
    if size_bytes > max_upload_bytes:
        raise ValidationError({"sizeBytes": "This upload exceeds the configured size limit."})
    return safe_name, declared_type
