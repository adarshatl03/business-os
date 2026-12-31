from __future__ import annotations

from typing import Any

REDACTED = "[redacted]"
SENSITIVE_KEY_MARKERS = (
    "password",
    "token",
    "secret",
    "cookie",
    "authorization",
    "csrf",
    "recovery",
    "digest",
)


def redact_audit_value(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            if _is_sensitive_key(key_text):
                redacted[key_text] = REDACTED
            else:
                redacted[key_text] = redact_audit_value(item)
        return redacted
    if isinstance(value, list):
        return [redact_audit_value(item) for item in value]
    return value


def _is_sensitive_key(key: str) -> bool:
    lowered = key.casefold()
    return any(marker in lowered for marker in SENSITIVE_KEY_MARKERS)
