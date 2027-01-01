from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

EICAR_SIGNATURE = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"
LOCAL_SCANNERS = frozenset({"signature"})
REMOTE_ENVIRONMENTS = frozenset({"staging", "production"})


class ScanResult:
    CLEAN = "clean"
    INFECTED = "infected"
    FAILED = "failed"

    def __init__(self, status: str, detail: str = "") -> None:
        self.status = status
        self.detail = detail


def configured_scanner_name() -> str:
    return str(getattr(settings, "MALWARE_SCANNER", "")).strip().lower()


def require_malware_scanner_settings() -> str:
    app_env = str(getattr(settings, "APP_ENV", "")).strip() or "local"
    scanner = configured_scanner_name()
    if app_env in REMOTE_ENVIRONMENTS:
        if not scanner:
            raise ImproperlyConfigured(
                "Staging and production must set MALWARE_SCANNER to a dedicated scanner."
            )
        if scanner in LOCAL_SCANNERS:
            raise ImproperlyConfigured(
                "Staging and production must not use the local signature scanner."
            )
        return scanner
    if not scanner:
        return "signature"
    return scanner


def scan_bytes(payload: bytes) -> ScanResult:
    app_env = str(getattr(settings, "APP_ENV", "")).strip() or "local"
    scanner = configured_scanner_name()
    if app_env in REMOTE_ENVIRONMENTS:
        if not scanner or scanner in LOCAL_SCANNERS:
            return ScanResult(ScanResult.FAILED, "dedicated_scanner_required")
        return ScanResult(ScanResult.FAILED, "scanner_unavailable")
    if not scanner:
        scanner = "signature"
    if scanner == "signature":
        if EICAR_SIGNATURE in payload:
            return ScanResult(ScanResult.INFECTED, "signature")
        return ScanResult(ScanResult.CLEAN, "signature")
    return ScanResult(ScanResult.FAILED, "scanner_unavailable")
