"""Test settings. All automated tests require PostgreSQL via DATABASE_URL."""

import os

from django.core.exceptions import ImproperlyConfigured

# Create and migrate the test database as the owner role. Pytest then switches
# the default connection to the restricted runtime role.
os.environ["DJANGO_USE_OWNER_DB"] = "1"

from config.settings import *  # noqa: E402, F403
from config.settings import DATABASES  # noqa: E402

DEBUG = False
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
