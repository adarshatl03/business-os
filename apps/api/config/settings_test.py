"""Test settings. All automated tests require PostgreSQL via DATABASE_URL."""

import os

from django.core.exceptions import ImproperlyConfigured

# Create and migrate the test database as the owner role. Pytest then switches
# the default connection to the restricted runtime role.
os.environ["DJANGO_USE_OWNER_DB"] = "1"

from config.fernet_key import require_identity_mfa_fernet_key  # noqa: E402
from config.settings import *  # noqa: E402, F403
from config.settings import DATABASES, IDENTITY_MFA_FERNET_KEY, SECRET_KEY  # noqa: E402

DEBUG = False
if not IDENTITY_MFA_FERNET_KEY:
    import base64
    import hashlib

    IDENTITY_MFA_FERNET_KEY = base64.urlsafe_b64encode(
        hashlib.sha256(f"businessos-test-mfa:{SECRET_KEY}".encode()).digest()
    ).decode("ascii")
IDENTITY_MFA_FERNET_KEY = require_identity_mfa_fernet_key(
    IDENTITY_MFA_FERNET_KEY,
    missing_message="IDENTITY_MFA_FERNET_KEY must be set to encrypt MFA secrets.",
)
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
    }
}

if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured(
        "Test settings require DATABASE_URL with a postgres:// or postgresql:// URL. "
        "SQLite is bootstrap-only and is not an acceptable test database."
    )
