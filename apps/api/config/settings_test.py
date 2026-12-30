"""Test settings. All automated tests require PostgreSQL via DATABASE_URL."""

from django.core.exceptions import ImproperlyConfigured

from config.settings import *  # noqa: F403
from config.settings import DATABASES

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured(
        "Test settings require DATABASE_URL with a postgres:// or postgresql:// URL. "
        "SQLite is bootstrap-only and is not an acceptable test database."
    )
