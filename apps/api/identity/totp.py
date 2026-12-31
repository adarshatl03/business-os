from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _normalize_secret(secret: str) -> bytes:
    padded = secret.strip().upper()
    padded += "=" * ((8 - len(padded) % 8) % 8)
    return base64.b32decode(padded, casefold=True)


def totp_code(secret: str, *, for_time: int | None = None, step: int = 30, digits: int = 6) -> str:
    counter = int((for_time if for_time is not None else time.time()) // step)
    digest = hmac.new(_normalize_secret(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    truncated = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(truncated % (10**digits)).zfill(digits)


def verify_totp(secret: str, code: str, *, for_time: int | None = None, window: int = 1) -> bool:
    if not isinstance(code, str) or not code.isdigit() or len(code) != 6:
        return False
    now = int(for_time if for_time is not None else time.time())
    for delta in range(-window, window + 1):
        candidate = totp_code(secret, for_time=now + (delta * 30))
        if hmac.compare_digest(candidate, code):
            return True
    return False
