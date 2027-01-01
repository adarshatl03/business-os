"""Production settings. Secrets come from the environment only."""

import os

from config.csrf_origins import require_csrf_trusted_origins
from config.fernet_key import require_identity_mfa_fernet_key
from config.settings import *  # noqa: F403
from config.settings import IDENTITY_MFA_FERNET_KEY
from files.object_storage import require_object_storage_settings

DEBUG = False
APP_ENV = "production"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
IDENTITY_MFA_FERNET_KEY = require_identity_mfa_fernet_key(
    IDENTITY_MFA_FERNET_KEY,
    missing_message="IDENTITY_MFA_FERNET_KEY must be set in production.",
)
CSRF_TRUSTED_ORIGINS = require_csrf_trusted_origins(
    missing_message="CSRF_TRUSTED_ORIGINS must be set in production.",
)
require_object_storage_settings(
    {
        "app_env": APP_ENV,
        "endpoint": os.environ.get("OBJECT_STORAGE_ENDPOINT", ""),
        "bucket": os.environ.get("OBJECT_STORAGE_BUCKET", ""),
        "access_key": os.environ.get("OBJECT_STORAGE_ACCESS_KEY", ""),
        "secret_key": os.environ.get("OBJECT_STORAGE_SECRET_KEY", ""),
        "region": os.environ.get("OBJECT_STORAGE_REGION", "us-east-1"),
    }
)
