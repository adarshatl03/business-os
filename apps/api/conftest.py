import os

import pytest
from django.db import connection


def pytest_configure() -> None:
    os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret")
    os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):  # noqa: ARG001
    with django_db_blocker.unblock():
        if connection.vendor != "postgresql":
            pytest.fail(
                "Integration tests require PostgreSQL. Set DATABASE_URL to a postgres:// URL."
            )
