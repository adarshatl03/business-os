from __future__ import annotations

import os
from urllib.parse import urlparse, urlunparse

import psycopg
from django.conf import settings
from django.db import connection
from psycopg import sql

RUNTIME_ROLE = "businessos_app"
TENANT_TABLES = (
    "tenancy_organization",
    "tenancy_workspace",
    "tenancy_membership",
    "tenancy_invitation",
    "tenancy_organizationdeletionrequest",
    "policy_role",
    "policy_roleassignment",
    "policy_permissionpolicy",
    "policy_fieldpermission",
    "policy_supportgrant",
    "applications_application",
    "applications_navigationitem",
    "applications_schemamigrationpreview",
    "applications_schemamigrationrun",
    "entities_entity",
    "entities_entityfield",
    "entities_entityfieldoption",
    "forms_form",
    "views_view",
    "records_entityrecord",
    "records_recordlink",
    "records_recorduniquevalue",
    "records_recordsequence",
    "records_idempotencyreceipt",
    "records_savedfilter",
    "records_importpreview",
    "records_importjob",
    "records_exportartifact",
    "files_storedfile",
    "files_recordattachment",
)
RUNTIME_APPEND_TABLES = (
    "audit_auditevent",
    "applications_applicationversion",
    "entities_entityversion",
    "forms_formversion",
    "views_viewversion",
    "records_recordrevision",
)
RUNTIME_TABLES = TENANT_TABLES + (
    "identity_user",
    "identity_user_groups",
    "identity_user_user_permissions",
    "identity_emailverificationtoken",
    "identity_passwordresettoken",
    "identity_mfachallenge",
    "identity_mfarecoverycode",
    "django_session",
    "django_content_type",
    "auth_permission",
    "auth_group",
    "auth_group_permissions",
    "django_admin_log",
    "bootstrap_environmentseed",
)
RUNTIME_SELECT_TABLES = ("django_migrations",)


def runtime_password() -> str:
    return os.environ.get("DATABASE_APP_PASSWORD", "businessos_app")


def _current_database_name() -> str:
    live_name = connection.settings_dict.get("NAME")
    if live_name:
        return str(live_name)
    url = os.environ.get("DATABASE_URL") or ""
    if url:
        return urlparse(url).path.lstrip("/")
    return str(settings.DATABASES["default"].get("NAME") or "businessos")


def _owner_connection_params(database_name: str | None = None) -> dict[str, str]:
    url = os.environ.get("MIGRATION_DATABASE_URL") or os.environ.get("DATABASE_URL") or ""
    dbname = database_name or _current_database_name()
    if url:
        parsed = urlparse(url)
        return {
            "dbname": dbname,
            "user": parsed.username or "businessos",
            "password": parsed.password or "businessos",
            "host": parsed.hostname or "127.0.0.1",
            "port": str(parsed.port or 5432),
        }
    default = settings.DATABASES["default"]
    return {
        "dbname": dbname,
        "user": str(default.get("USER") or "businessos"),
        "password": str(default.get("PASSWORD") or "businessos"),
        "host": str(default.get("HOST") or "127.0.0.1"),
        "port": str(default.get("PORT") or "5432"),
    }


def owner_connect(database_name: str | None = None) -> psycopg.Connection:
    params = _owner_connection_params(database_name)
    return psycopg.connect(
        dbname=params["dbname"],
        user=params["user"],
        password=params["password"],
        host=params["host"],
        port=params["port"],
        autocommit=True,
    )


def runtime_connect(database_name: str | None = None) -> psycopg.Connection:
    params = _owner_connection_params(database_name)
    return psycopg.connect(
        dbname=params["dbname"],
        user=RUNTIME_ROLE,
        password=runtime_password(),
        host=params["host"],
        port=params["port"],
    )


def runtime_database_url(database_name: str | None = None) -> str:
    params = _owner_connection_params(database_name)
    return urlunparse(
        urlparse(os.environ.get("DATABASE_URL") or "postgres://localhost/businessos")._replace(
            netloc=f"{RUNTIME_ROLE}:{runtime_password()}@{params['host']}:{params['port']}",
            path=f"/{params['dbname']}",
        )
    )


def ensure_runtime_role() -> None:
    password = runtime_password()
    with owner_connect() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [RUNTIME_ROLE])
            statement = (
                "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOINHERIT NOBYPASSRLS"
                if cursor.fetchone() is None
                else "ALTER ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOINHERIT NOBYPASSRLS"
            )
            cursor.execute(
                sql.SQL(statement).format(sql.Identifier(RUNTIME_ROLE), sql.Literal(password))
            )


def _grant_with_cursor(cursor, dbname: str) -> None:  # type: ignore[no-untyped-def]
    cursor.execute(
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
            sql.Identifier(dbname),
            sql.Identifier(RUNTIME_ROLE),
        )
    )
    cursor.execute(
        sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(RUNTIME_ROLE))
    )
    for table in RUNTIME_TABLES:
        cursor.execute("SELECT to_regclass(%s)", [f"public.{table}"])
        if cursor.fetchone()[0] is None:
            continue
        cursor.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {} TO {}").format(
                sql.Identifier(table),
                sql.Identifier(RUNTIME_ROLE),
            )
        )
    for table in RUNTIME_APPEND_TABLES:
        cursor.execute("SELECT to_regclass(%s)", [f"public.{table}"])
        if cursor.fetchone()[0] is None:
            continue
        cursor.execute(
            sql.SQL("GRANT SELECT, INSERT ON TABLE {} TO {}").format(
                sql.Identifier(table),
                sql.Identifier(RUNTIME_ROLE),
            )
        )
    for table in RUNTIME_SELECT_TABLES:
        cursor.execute("SELECT to_regclass(%s)", [f"public.{table}"])
        if cursor.fetchone()[0] is None:
            continue
        cursor.execute(
            sql.SQL("GRANT SELECT ON TABLE {} TO {}").format(
                sql.Identifier(table),
                sql.Identifier(RUNTIME_ROLE),
            )
        )
    cursor.execute(
        """
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'S'
        """
    )
    for (sequence_name,) in cursor.fetchall():
        cursor.execute(
            sql.SQL("GRANT USAGE, SELECT ON SEQUENCE {} TO {}").format(
                sql.Identifier(sequence_name),
                sql.Identifier(RUNTIME_ROLE),
            )
        )
    cursor.execute(
        "SELECT to_regprocedure(%s)",
        ["tenancy_lookup_invitation_for_accept(uuid,text)"],
    )
    if cursor.fetchone()[0] is not None:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION "
            "tenancy_lookup_invitation_for_accept(uuid, text) TO businessos_app"
        )
    cursor.execute(
        "SELECT to_regprocedure(%s)",
        ["records_sync_field_query_indexes(uuid)"],
    )
    if cursor.fetchone()[0] is not None:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION records_sync_field_query_indexes(uuid) TO businessos_app"
        )
    cursor.execute(
        "SELECT to_regprocedure(%s)",
        ["records_queued_import_job_organizations()"],
    )
    if cursor.fetchone()[0] is not None:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION records_queued_import_job_organizations() TO businessos_app"
        )
    cursor.execute(
        "SELECT to_regprocedure(%s)",
        ["tenancy_worker_organization_ids()"],
    )
    if cursor.fetchone()[0] is not None:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION tenancy_worker_organization_ids() TO businessos_app"
        )


def grant_runtime_on_current_database() -> None:
    if connection.vendor != "postgresql":
        return
    ensure_runtime_role()
    params = _owner_connection_params()
    current_user = str(connection.settings_dict.get("USER") or "")
    if current_user == RUNTIME_ROLE:
        with owner_connect() as conn:
            with conn.cursor() as cursor:
                _grant_with_cursor(cursor, params["dbname"])
        return
    with connection.cursor() as cursor:
        _grant_with_cursor(cursor, params["dbname"])
