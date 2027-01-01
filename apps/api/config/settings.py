"""Django settings for the BusinessOS API modular monolith."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse, urlunparse

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None or value == "":
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


APP_ENV = os.environ.get("APP_ENV", "local").strip() or "local"
OBJECT_STORAGE_ENDPOINT = os.environ.get("OBJECT_STORAGE_ENDPOINT", "").strip()
OBJECT_STORAGE_BUCKET = os.environ.get("OBJECT_STORAGE_BUCKET", "").strip()
OBJECT_STORAGE_ACCESS_KEY = os.environ.get("OBJECT_STORAGE_ACCESS_KEY", "").strip()
OBJECT_STORAGE_SECRET_KEY = os.environ.get("OBJECT_STORAGE_SECRET_KEY", "").strip()
OBJECT_STORAGE_REGION = os.environ.get("OBJECT_STORAGE_REGION", "us-east-1").strip() or "us-east-1"

SECRET_KEY = env("DJANGO_SECRET_KEY")
IDENTITY_MFA_FERNET_KEY = os.environ.get("IDENTITY_MFA_FERNET_KEY", "").strip()
DEBUG = env_bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = [
    host.strip() for host in env("DJANGO_ALLOWED_HOSTS", "localhost").split(",") if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "health",
    "bootstrap",
    "identity",
    "tenancy",
    "policy",
    "audit",
    "applications",
    "entities",
    "forms",
    "views",
    "records",
    "files",
]

AUTH_USER_MODEL = "identity.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.security_headers.SecurityHeadersMiddleware",
    "config.request_id.RequestIdMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "identity.middleware.MfaSessionMiddleware",
    "identity.enrollment_middleware.PrivilegedMfaEnrollmentMiddleware",
    "tenancy.middleware.TenantDatabaseContextMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "config.logging.JsonLogFormatter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.environ.get("LOG_LEVEL", "INFO"),
    },
}

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


def database_from_url(url: str) -> dict:
    parsed = urlparse(url)
    if parsed.scheme in {"postgres", "postgresql"}:
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": parsed.username or "",
            "PASSWORD": parsed.password or "",
            "HOST": parsed.hostname or "",
            "PORT": str(parsed.port or 5432),
        }
    raise RuntimeError("DATABASE_URL must be a postgres:// or postgresql:// URL")


def runtime_database_url(owner_url: str) -> str:
    explicit = os.environ.get("DATABASE_RUNTIME_URL", "").strip()
    if explicit:
        return explicit
    parsed = urlparse(owner_url)
    password = os.environ.get("DATABASE_APP_PASSWORD", "businessos_app")
    host = parsed.hostname or "127.0.0.1"
    netloc = f"businessos_app:{password}@{host}"
    if parsed.port:
        netloc = f"{netloc}:{parsed.port}"
    return urlunparse(parsed._replace(netloc=netloc))


DATABASE_URL = os.environ.get("DATABASE_URL", "")
MIGRATION_DATABASE_URL = os.environ.get("MIGRATION_DATABASE_URL", DATABASE_URL)
if DATABASE_URL:
    owner_database = database_from_url(MIGRATION_DATABASE_URL or DATABASE_URL)
    if os.environ.get("DJANGO_USE_OWNER_DB") == "1":
        DATABASES = {"default": owner_database}
    else:
        DATABASES = {"default": database_from_url(runtime_database_url(DATABASE_URL))}
else:
    # Local bootstrap only. PostgreSQL remains the required engine for integration tests.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DEFAULT_FROM_EMAIL = "noreply@localhost"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "businessos-local",
    }
}

IDENTITY_VERIFICATION_TTL_SECONDS = 60 * 60 * 24
IDENTITY_PASSWORD_RESET_TTL_SECONDS = 60 * 60
IDENTITY_MFA_CHALLENGE_TTL_SECONDS = 5 * 60
IDENTITY_MFA_VERIFY_IP_LIMIT = 20
IDENTITY_THROTTLE_WINDOW_SECONDS = 15 * 60
IDENTITY_REGISTER_IP_LIMIT = 20
IDENTITY_REGISTER_EMAIL_LIMIT = 5
IDENTITY_RESEND_IP_LIMIT = 20
IDENTITY_RESEND_EMAIL_LIMIT = 3
IDENTITY_VERIFY_IP_LIMIT = 30
IDENTITY_LOGIN_IP_LIMIT = 20
IDENTITY_LOGIN_EMAIL_LIMIT = 10
IDENTITY_FORGOT_IP_LIMIT = 20
IDENTITY_FORGOT_EMAIL_LIMIT = 3
IDENTITY_RESET_IP_LIMIT = 30
TENANCY_INVITATION_TTL_SECONDS = 60 * 60 * 24 * 7
TENANCY_INVITE_IP_LIMIT = 30
TENANCY_INVITE_EMAIL_LIMIT = 10
TENANCY_INVITE_ACCEPT_IP_LIMIT = 30
TENANCY_OWNER_TRANSFER_IP_LIMIT = 20
TENANCY_OWNER_TRANSFER_USER_LIMIT = 10
QUERY_RATE_LIMIT = 60
QUERY_RATE_WINDOW_SECONDS = 60
QUERY_STATEMENT_TIMEOUT_MS = 5000
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", "10485760"))
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_BYTES + 65_536
IMPORT_BATCH_SIZE = int(os.environ.get("IMPORT_BATCH_SIZE", "100"))
EXPORT_MAX_ROWS = int(os.environ.get("EXPORT_MAX_ROWS", "1000"))
EXPORT_ARTIFACT_TTL_SECONDS = int(os.environ.get("EXPORT_ARTIFACT_TTL_SECONDS", "3600"))
MAX_FILES_PER_ORGANIZATION = int(os.environ.get("MAX_FILES_PER_ORGANIZATION", "1000"))
MAX_PENDING_UPLOADS_PER_ACTOR = int(os.environ.get("MAX_PENDING_UPLOADS_PER_ACTOR", "20"))
UPLOAD_URL_TTL_SECONDS = int(os.environ.get("UPLOAD_URL_TTL_SECONDS", "300"))
DOWNLOAD_URL_TTL_SECONDS = int(os.environ.get("DOWNLOAD_URL_TTL_SECONDS", "60"))
PENDING_UPLOAD_TTL_SECONDS = int(os.environ.get("PENDING_UPLOAD_TTL_SECONDS", "86400"))
UNATTACHED_FILE_RETENTION_SECONDS = int(
    os.environ.get("UNATTACHED_FILE_RETENTION_SECONDS", "604800")
)
REJECTED_FILE_RETENTION_SECONDS = int(os.environ.get("REJECTED_FILE_RETENTION_SECONDS", "604800"))
MALWARE_SCANNER = os.environ.get("MALWARE_SCANNER", "").strip()

SESSION_COOKIE_AGE = 60 * 60 * 8
SESSION_SAVE_EVERY_REQUEST = False
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "identity.csrf.csrf_failure"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "identity.authentication.SessionAuthenticationWithChallenge",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "health.exceptions.safe_exception_handler",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "BusinessOS API",
    "DESCRIPTION": (
        "Generated from implemented Django REST routes. Unimplemented contract paths are omitted."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
}

MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.console.EmailBackend",
    },
}
