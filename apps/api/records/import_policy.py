"""Pinned pilot import write, duplicate, atomicity and retry policy."""

from __future__ import annotations

from typing import Any

IMPORT_POLICY_VERSION = 1
IMPORT_POLICY: dict[str, Any] = {
    "formatVersion": IMPORT_POLICY_VERSION,
    "writeMode": "create",
    "upsert": False,
    "matchingKey": None,
    "uniqueCollision": "reject",
    "atomicity": "all_or_nothing",
    "partialMode": False,
    "previewUploadIdempotency": "none",
    "mappingUpdate": "last_write_wins",
    "commitIdempotency": "required",
    "commitRetry": (
        "same Idempotency-Key and payload replay the recorded outcome; "
        "a different payload returns 409 IDEMPOTENCY_KEY_REUSED"
    ),
}


def import_policy_document() -> dict[str, Any]:
    return dict(IMPORT_POLICY)
