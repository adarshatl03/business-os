"""Test settings. Integration tests must set DATABASE_URL to PostgreSQL."""

from config.settings import *  # noqa: F403

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
