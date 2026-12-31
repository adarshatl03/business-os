import os
from urllib.parse import urlparse

import pytest
from django.conf import settings
from django.db import connection, connections


def pytest_configure() -> None:
    os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret")
    os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")


def _owner_credentials() -> tuple[str, str]:
    parsed = urlparse(os.environ.get("DATABASE_URL") or "")
    return parsed.username or "businessos", parsed.password or "businessos"


def _set_database_credentials(user: str, password: str) -> None:
    connections.close_all()
    settings.DATABASES["default"]["USER"] = user
    settings.DATABASES["default"]["PASSWORD"] = password
    connection.settings_dict["USER"] = user
    connection.settings_dict["PASSWORD"] = password


def _activate_runtime_database() -> None:
    from tenancy.db_roles import RUNTIME_ROLE, runtime_password

    _set_database_credentials(RUNTIME_ROLE, runtime_password())


def _activate_owner_database() -> None:
    user, password = _owner_credentials()
    _set_database_credentials(user, password)


def _grant_test_truncate() -> None:
    from psycopg import sql

    from tenancy.db_roles import RUNTIME_ROLE, owner_connect

    with owner_connect() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
                """
            )
            for (table_name,) in cursor.fetchall():
                cursor.execute(
                    sql.SQL("GRANT TRUNCATE ON TABLE {} TO {}").format(
                        sql.Identifier(table_name),
                        sql.Identifier(RUNTIME_ROLE),
                    )
                )


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):  # noqa: ARG001
    with django_db_blocker.unblock():
        if connection.vendor != "postgresql":
            pytest.fail(
                "Integration tests require PostgreSQL. Set DATABASE_URL to a postgres:// URL."
            )
        from tenancy.db_roles import grant_runtime_on_current_database

        grant_runtime_on_current_database()
        _grant_test_truncate()
        _activate_runtime_database()
    yield
    with django_db_blocker.unblock():
        _activate_owner_database()
