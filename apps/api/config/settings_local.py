"""Local development settings."""

import os

from django.core.exceptions import ImproperlyConfigured

from config.settings import *  # noqa: F403
from config.settings import IDENTITY_MFA_FERNET_KEY

DEBUG = True
if not IDENTITY_MFA_FERNET_KEY:
    raise ImproperlyConfigured(
        "IDENTITY_MFA_FERNET_KEY must be set for local MFA secret encryption."
    )
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3010,http://127.0.0.1:3010",
    ).split(",")
    if origin.strip()
]
