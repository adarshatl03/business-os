"""Staging settings. Secrets come from the environment only."""

from django.core.exceptions import ImproperlyConfigured

from config.settings import *  # noqa: F403
from config.settings import IDENTITY_MFA_FERNET_KEY

DEBUG = False
if not IDENTITY_MFA_FERNET_KEY:
    raise ImproperlyConfigured("IDENTITY_MFA_FERNET_KEY must be set in staging.")
