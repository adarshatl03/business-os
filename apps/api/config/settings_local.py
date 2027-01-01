"""Local development settings."""

import os

from config.fernet_key import require_identity_mfa_fernet_key
from config.settings import *  # noqa: F403
from config.settings import IDENTITY_MFA_FERNET_KEY

DEBUG = True
APP_ENV = os.environ.get("APP_ENV", "local").strip() or "local"
OBJECT_STORAGE_ENDPOINT = (
    os.environ.get("OBJECT_STORAGE_ENDPOINT", "http://127.0.0.1:8333").strip()
    or "http://127.0.0.1:8333"
)
OBJECT_STORAGE_BUCKET = (
    os.environ.get("OBJECT_STORAGE_BUCKET", "businessos-local").strip() or "businessos-local"
)
OBJECT_STORAGE_ACCESS_KEY = (
    os.environ.get("OBJECT_STORAGE_ACCESS_KEY", "businessos").strip() or "businessos"
)
OBJECT_STORAGE_SECRET_KEY = (
    os.environ.get("OBJECT_STORAGE_SECRET_KEY", "businessos-local-storage").strip()
    or "businessos-local-storage"
)
OBJECT_STORAGE_REGION = os.environ.get("OBJECT_STORAGE_REGION", "us-east-1").strip() or "us-east-1"
MALWARE_SCANNER = os.environ.get("MALWARE_SCANNER", "signature").strip() or "signature"
IDENTITY_MFA_FERNET_KEY = require_identity_mfa_fernet_key(
    IDENTITY_MFA_FERNET_KEY,
    missing_message="IDENTITY_MFA_FERNET_KEY must be set for local MFA secret encryption.",
)
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3010,http://127.0.0.1:3010",
    ).split(",")
    if origin.strip()
]
