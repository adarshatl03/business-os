"""Production settings. Secrets come from the environment only."""

from django.core.exceptions import ImproperlyConfigured

from config.settings import *  # noqa: F403
from config.settings import IDENTITY_MFA_FERNET_KEY

DEBUG = False
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
if not IDENTITY_MFA_FERNET_KEY:
    raise ImproperlyConfigured("IDENTITY_MFA_FERNET_KEY must be set in production.")
