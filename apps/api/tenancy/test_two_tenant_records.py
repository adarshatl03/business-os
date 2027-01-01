from types import SimpleNamespace
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from files.models import StoredFile
from files.test_download_api import PDF_BYTES, _put_bytes
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, PermissionPolicy, Role
from records.import_jobs import enqueue_import_commit, process_queued_import_jobs
from records.models import EntityRecord, RecordLink
from tenancy.db_roles import grant_runtime_on_current_database, runtime_connect
from tenancy.models import Membership, Workspace
from tenancy.scope import tenant_cache_key
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

SHARED_TITLE = "Shared isolation title"


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _activate_user(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _login(client: APIClient, email: str, password: str) -> None:
    response = client.post(
        "/api/v1/auth/login",
        {"email": email, "password": password},
        format="json",
    )
    if response.status_code != 200:
        raise AssertionError(response.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


def _csv_file(name: str, body: str) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, body.encode("utf-8"), content_type="text/csv")


def _grant_export(organization, role_key: str, record_scope: str) -> None:
    with transaction.atomic():
        bind_tenant(organization)
        role = Role.objects.get(organization=organization, key=role_key)
        PermissionPolicy.objects.create(
            organization=organization,
            role=role,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.export",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": record_scope},
        )
        organization.policy_revision += 1
        organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()


def _schema_fields(*fields: EntityField) -> list[dict[str, object]]:
    return [
        {
            "id": str(field.id),
            "alias": field.alias,
            "label": field.label,
            "fieldType": field.field_type,
            "readOnly": False,
        }
        for field in fields
    ]


def provision_record_tenant(
    *,
    slug: str,
    owner_email: str,
    employee_email: str,
    password: str,
    title_value: str,
) -> SimpleNamespace:
    owner = _activate_user(owner_email, password)
    employee = _activate_user(employee_email, password)
    organization = provision_organization(actor=owner, name=f"Org {slug}", slug=slug)
    with transaction.atomic():
        bind_tenant(organization)
        invitation = issue_invitation(
            actor=owner,
            organization=organization,
            email=employee.email,
            role=Membership.Role.MEMBER,
        )
    membership = accept_invitation(
        actor=employee,
        invitation_id=invitation.id,
        raw_token=_token_from_outbox(),
    )
    with transaction.atomic():
        bind_tenant(organization)
        workspace = Workspace.objects.get(organization=organization, is_default=True)
        application = Application.objects.create(
            organization=organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        vendor_entity = Entity.objects.create(
            organization=organization,
            application=application,
            name="Vendor",
            alias="vendor",
        )
        request_entity = Entity.objects.create(
            organization=organization,
            application=application,
            name="Request",
            alias="request",
        )
        vendor_name = EntityField.objects.create(
            organization=organization,
            entity=vendor_entity,
            alias="name",
            label="Name",
            field_type=EntityField.FieldType.TEXT,
            required=True,
            searchable=True,
        )
        title = EntityField.objects.create(
            organization=organization,
            entity=request_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
            searchable=True,
        )
        vendor_lookup = EntityField.objects.create(
            organization=organization,
            entity=request_entity,
            alias="vendor",
            label="Vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(vendor_entity.id)},
        )
        documents = EntityField.objects.create(
            organization=organization,
            entity=request_entity,
            alias="documents",
            label="Documents",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={},
        )
        for field in (vendor_name, title, vendor_lookup, documents):
            seed_default_field_permissions(organization=organization, field=field)
        vendor_schema = EntityVersion.objects.create(
            organization=organization,
            entity=vendor_entity,
            sequence=1,
            schema={
                "formatVersion": 1,
                "entityId": str(vendor_entity.id),
                "alias": "vendor",
                "name": "Vendor",
                "fields": _schema_fields(vendor_name),
            },
            checksum=f"sha256:{slug}-vendor",
            published_by=owner,
            published_at=timezone.now(),
        )
        request_schema = EntityVersion.objects.create(
            organization=organization,
            entity=request_entity,
            sequence=1,
            schema={
                "formatVersion": 1,
                "entityId": str(request_entity.id),
                "alias": "request",
                "name": "Request",
                "fields": _schema_fields(title, vendor_lookup, documents),
            },
            checksum=f"sha256:{slug}-request",
            published_by=owner,
            published_at=timezone.now(),
        )
        vendor_entity.active_version = vendor_schema
        vendor_entity.save(update_fields=["active_version", "updated_at"])
        request_entity.active_version = request_schema
        request_entity.save(update_fields=["active_version", "updated_at"])
    _grant_export(organization, "employee", "own")
    owner_client = _csrf_client()
    employee_client = _csrf_client()
    _login(owner_client, owner.email, password)
    _login(employee_client, employee.email, password)
    vendor = employee_client.post(
        f"/api/v1/organizations/{organization.id}/entities/{vendor_entity.id}/records",
        {"schemaVersionId": str(vendor_schema.id), "data": {str(vendor_name.id): "Acme"}},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    if vendor.status_code != 201:
        raise AssertionError(vendor.content)
    vendor_id = vendor.json()["record"]["id"]
    created = employee_client.post(
        f"/api/v1/organizations/{organization.id}/entities/{request_entity.id}/records",
        {
            "schemaVersionId": str(request_schema.id),
            "data": {
                str(title.id): title_value,
                str(vendor_lookup.id): vendor_id,
            },
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    if created.status_code != 201:
        raise AssertionError(created.content)
    record = created.json()["record"]
    initiated = employee_client.post(
        f"/api/v1/organizations/{organization.id}/files/uploads",
        {
            "filename": "invoice.pdf",
            "contentType": "application/pdf",
            "sizeBytes": len(PDF_BYTES),
        },
        format="json",
    )
    if initiated.status_code != 201:
        raise AssertionError(initiated.content)
    upload = initiated.json()
    _put_bytes(upload["uploadUrl"], upload["uploadHeaders"], PDF_BYTES)
    finalized = employee_client.post(
        f"/api/v1/organizations/{organization.id}/files/{upload['fileId']}/finalize",
        {},
        format="json",
    )
    if finalized.status_code != 200:
        raise AssertionError(finalized.content)
    linked = employee_client.post(
        f"/api/v1/organizations/{organization.id}/records/{record['id']}/attachments",
        {
            "fieldId": str(documents.id),
            "fileId": upload["fileId"],
            "expectedRecordVersion": record["recordVersion"],
        },
        format="json",
    )
    if linked.status_code != 201:
        raise AssertionError(linked.content)
    return SimpleNamespace(
        owner=owner,
        employee=employee,
        membership=membership,
        organization=organization,
        owner_client=owner_client,
        employee_client=employee_client,
        vendor_entity=vendor_entity,
        request_entity=request_entity,
        title=title,
        vendor_lookup=vendor_lookup,
        documents=documents,
        vendor_schema=vendor_schema,
        request_schema=request_schema,
        vendor_id=vendor_id,
        record=record,
        file_id=upload["fileId"],
        title_value=title_value,
    )


class TwoTenantRecordApiIsolationTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.tenant_a = provision_record_tenant(
            slug="record-iso-a",
            owner_email="record-iso-owner-a@example.com",
            employee_email="record-iso-emp-a@example.com",
            password=self.password,
            title_value=SHARED_TITLE,
        )
        self.tenant_b = provision_record_tenant(
            slug="record-iso-b",
            owner_email="record-iso-owner-b@example.com",
            employee_email="record-iso-emp-b@example.com",
            password=self.password,
            title_value=SHARED_TITLE,
        )

    def test_direct_guessed_and_listed_records_stay_inside_tenant(self) -> None:
        client_a = self.tenant_a.employee_client
        org_a = self.tenant_a.organization.id
        org_b = self.tenant_b.organization.id
        record_a = self.tenant_a.record["id"]
        record_b = self.tenant_b.record["id"]
        own = client_a.get(f"/api/v1/organizations/{org_a}/records/{record_a}")
        foreign_org = client_a.get(f"/api/v1/organizations/{org_b}/records/{record_b}")
        mixed = client_a.get(f"/api/v1/organizations/{org_a}/records/{record_b}")
        guessed = client_a.get(f"/api/v1/organizations/{org_a}/records/{uuid4()}")
        listed = client_a.get(
            f"/api/v1/organizations/{org_a}/entities/{self.tenant_a.request_entity.id}/records"
        )
        foreign_list = client_a.get(
            f"/api/v1/organizations/{org_b}/entities/{self.tenant_b.request_entity.id}/records"
        )
        self.assertEqual(own.status_code, 200, own.content)
        self.assertEqual(own.json()["record"]["data"][str(self.tenant_a.title.id)], SHARED_TITLE)
        self.assertEqual(foreign_org.status_code, 404)
        self.assertEqual(mixed.status_code, 404)
        self.assertEqual(guessed.status_code, 404)
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual([item["id"] for item in listed.json()["items"]], [record_a])
        self.assertNotIn(record_b, listed.content.decode())
        self.assertEqual(foreign_list.status_code, 404)
        self.assertNotIn(str(org_b), own.content.decode())

    def test_query_search_and_lookup_do_not_return_the_other_tenant(self) -> None:
        client_a = self.tenant_a.employee_client
        org_a = self.tenant_a.organization.id
        queried = client_a.post(
            (
                f"/api/v1/organizations/{org_a}/entities/"
                f"{self.tenant_a.request_entity.id}/records/query"
            ),
            {"search": SHARED_TITLE, "pageSize": 10},
            format="json",
        )
        lookups = client_a.get(
            f"/api/v1/organizations/{org_a}/entities/"
            f"{self.tenant_a.vendor_entity.id}/lookups?search=Acme"
        )
        self.assertEqual(queried.status_code, 200, queried.content)
        queried_ids = [item["id"] for item in queried.json()["items"]]
        self.assertEqual(queried_ids, [self.tenant_a.record["id"]])
        self.assertEqual(queried.json()["total"], 1)
        self.assertNotIn(self.tenant_b.record["id"], queried.content.decode())
        self.assertEqual(lookups.status_code, 200, lookups.content)
        lookup_ids = [item["id"] for item in lookups.json()["items"]]
        self.assertEqual(lookup_ids, [self.tenant_a.vendor_id])
        self.assertNotIn(self.tenant_b.vendor_id, lookups.content.decode())

    def test_record_file_and_organization_exports_omit_the_other_tenant(self) -> None:
        client_a = self.tenant_a.employee_client
        org_a = self.tenant_a.organization.id
        org_b = self.tenant_b.organization.id
        exported = client_a.post(
            (
                f"/api/v1/organizations/{org_a}/entities/"
                f"{self.tenant_a.request_entity.id}/records/export"
            ),
            {"mode": "all"},
            format="json",
        )
        self.assertEqual(exported.status_code, 202, exported.content)
        export_id = exported.json()["id"]
        download = client_a.get(f"/api/v1/organizations/{org_a}/exports/{export_id}/download")
        self.assertEqual(download.status_code, 200, download.content)
        csv_body = download.content.decode()
        self.assertIn(SHARED_TITLE, csv_body)
        self.assertNotIn(self.tenant_b.record["id"], csv_body)
        foreign_export = client_a.get(f"/api/v1/organizations/{org_b}/exports/{export_id}/download")
        mixed_export = client_a.get(f"/api/v1/organizations/{org_a}/exports/{uuid4()}/download")
        self.assertEqual(foreign_export.status_code, 404)
        self.assertEqual(mixed_export.status_code, 404)
        file_meta = client_a.get(f"/api/v1/organizations/{org_a}/files/{self.tenant_a.file_id}")
        foreign_file = client_a.get(f"/api/v1/organizations/{org_b}/files/{self.tenant_b.file_id}")
        mixed_file = client_a.get(f"/api/v1/organizations/{org_a}/files/{self.tenant_b.file_id}")
        foreign_download = client_a.post(
            f"/api/v1/organizations/{org_b}/files/{self.tenant_b.file_id}/download",
            {},
            format="json",
        )
        self.assertEqual(file_meta.status_code, 200, file_meta.content)
        self.assertEqual(foreign_file.status_code, 404)
        self.assertEqual(mixed_file.status_code, 404)
        self.assertEqual(foreign_download.status_code, 404)
        _grant_export(self.tenant_a.organization, "owner", "all")
        bind_tenant(self.tenant_a.organization)
        owner_role = Role.objects.get(organization=self.tenant_a.organization, key="owner")
        PermissionPolicy.objects.create(
            organization=self.tenant_a.organization,
            role=owner_role,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.read",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": "all"},
        )
        FieldPermission.objects.create(
            organization=self.tenant_a.organization,
            role=owner_role,
            field_id=self.tenant_a.title.id,
            access=FieldPermission.Access.READ,
        )
        FieldPermission.objects.create(
            organization=self.tenant_a.organization,
            role=owner_role,
            field_id=self.tenant_a.documents.id,
            access=FieldPermission.Access.READ,
        )
        self.tenant_a.organization.policy_revision += 1
        self.tenant_a.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()
        org_export = self.tenant_a.owner_client.post(
            f"/api/v1/organizations/{org_a}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(org_export.status_code, 200, org_export.content)
        encoded = org_export.content.decode()
        self.assertIn(self.tenant_a.record["id"], encoded)
        self.assertNotIn(self.tenant_b.record["id"], encoded)
        self.assertNotIn(self.tenant_b.file_id, encoded)
        self.assertNotIn("record-iso-emp-b@example.com", encoded)

    def test_sequential_record_requests_and_cache_keys_do_not_reuse_tenant_context(self) -> None:
        first = self.tenant_a.employee_client.get(
            f"/api/v1/organizations/{self.tenant_a.organization.id}/records/{self.tenant_a.record['id']}"
        )
        second = self.tenant_b.employee_client.get(
            f"/api/v1/organizations/{self.tenant_b.organization.id}/records/{self.tenant_b.record['id']}"
        )
        leak = self.tenant_a.employee_client.get(
            f"/api/v1/organizations/{self.tenant_b.organization.id}/records/{self.tenant_b.record['id']}"
        )
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(second.status_code, 200, second.content)
        self.assertEqual(leak.status_code, 404)
        cache.set(
            tenant_cache_key(self.tenant_a.organization.id, "records", "query"),
            self.tenant_a.record["id"],
            timeout=60,
        )
        cache.set(
            tenant_cache_key(self.tenant_b.organization.id, "records", "query"),
            self.tenant_b.record["id"],
            timeout=60,
        )
        self.assertEqual(
            cache.get(tenant_cache_key(self.tenant_a.organization.id, "records", "query")),
            self.tenant_a.record["id"],
        )
        self.assertEqual(
            cache.get(tenant_cache_key(self.tenant_b.organization.id, "records", "query")),
            self.tenant_b.record["id"],
        )


class TwoTenantRecordJoinAndWorkerIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        cache.clear()
        self.password = "synthetic-pass-1"
        self.tenant_a = provision_record_tenant(
            slug="record-join-a",
            owner_email="record-join-owner-a@example.com",
            employee_email="record-join-emp-a@example.com",
            password=self.password,
            title_value="Tenant A request",
        )
        self.tenant_b = provision_record_tenant(
            slug="record-join-b",
            owner_email="record-join-owner-b@example.com",
            employee_email="record-join-emp-b@example.com",
            password=self.password,
            title_value="Tenant B request",
        )

    def test_runtime_joins_cannot_cross_tenant_record_link_or_attachment_rows(self) -> None:
        org_a = str(self.tenant_a.organization.id)
        org_b = str(self.tenant_b.organization.id)
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [org_a])
                cursor.execute(
                    """
                    SELECT r.organization_id, l.organization_id, t.organization_id
                    FROM records_entityrecord r
                    JOIN records_recordlink l
                      ON l.source_record_id = r.id
                    JOIN records_entityrecord t
                      ON t.id = l.target_record_id
                    """
                )
                link_orgs = {(str(row[0]), str(row[1]), str(row[2])) for row in cursor.fetchall()}
                cursor.execute(
                    """
                    SELECT f.organization_id, a.organization_id, r.organization_id
                    FROM files_storedfile f
                    JOIN files_recordattachment a
                      ON a.file_id = f.id
                    JOIN records_entityrecord r
                      ON r.id = a.record_id
                    """
                )
                attachment_orgs = {
                    (str(row[0]), str(row[1]), str(row[2])) for row in cursor.fetchall()
                }
                cursor.execute(
                    """
                    SELECT count(*)
                    FROM records_entityrecord r
                    JOIN records_recordlink l
                      ON l.source_record_id = r.id
                    WHERE r.organization_id = %s
                    """,
                    [org_b],
                )
                foreign_link_count = cursor.fetchone()[0]
                cursor.execute("COMMIT")
        self.assertEqual(link_orgs, {(org_a, org_a, org_a)})
        self.assertEqual(attachment_orgs, {(org_a, org_a, org_a)})
        self.assertEqual(foreign_link_count, 0)
        with transaction.atomic():
            bind_tenant(self.tenant_a.organization)
            self.assertEqual(
                RecordLink.objects.filter(organization=self.tenant_b.organization).count(),
                0,
            )
            self.assertEqual(
                StoredFile.objects.filter(pk=self.tenant_b.file_id).count(),
                0,
            )
        with transaction.atomic():
            bind_tenant(self.tenant_b.organization)
            self.assertEqual(
                EntityRecord.objects.filter(pk=self.tenant_a.record["id"]).count(),
                0,
            )

    def test_import_worker_processes_each_tenant_without_mixing_records(self) -> None:
        for tenant, title in (
            (self.tenant_a, "Imported A"),
            (self.tenant_b, "Imported B"),
        ):
            uploaded = tenant.employee_client.post(
                (
                    f"/api/v1/organizations/{tenant.organization.id}/entities/"
                    f"{tenant.request_entity.id}/imports"
                ),
                {"file": _csv_file("requests.csv", f"Title\n{title}\n")},
                format="multipart",
            )
            self.assertEqual(uploaded.status_code, 201, uploaded.content)
            with transaction.atomic():
                bind_tenant(tenant.organization)
                queued = enqueue_import_commit(
                    organization=tenant.organization,
                    actor=tenant.employee,
                    membership=tenant.membership,
                    preview_id=uploaded.json()["id"],
                    idempotency_key=f"iso-import-{tenant.organization.slug}",
                    schema_version_id=tenant.request_schema.id,
                )
            self.assertEqual(queued["status"], "queued")
        processed = process_queued_import_jobs()
        self.assertGreaterEqual(processed, 2)
        with transaction.atomic():
            bind_tenant(self.tenant_a.organization)
            titles_a = {
                record.data.get(str(self.tenant_a.title.id))
                for record in EntityRecord.objects.filter(
                    entity=self.tenant_a.request_entity,
                    deleted_at__isnull=True,
                )
            }
        with transaction.atomic():
            bind_tenant(self.tenant_b.organization)
            titles_b = {
                record.data.get(str(self.tenant_b.title.id))
                for record in EntityRecord.objects.filter(
                    entity=self.tenant_b.request_entity,
                    deleted_at__isnull=True,
                )
            }
        self.assertEqual(titles_a, {"Tenant A request", "Imported A"})
        self.assertEqual(titles_b, {"Tenant B request", "Imported B"})
        self.assertNotIn("Imported B", titles_a)
        self.assertNotIn("Imported A", titles_b)
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM records_importjob")
                unbound_jobs = cursor.fetchone()[0]
                cursor.execute("SELECT count(*) FROM records_entityrecord")
                unbound_records = cursor.fetchone()[0]
                cursor.execute("COMMIT")
        self.assertEqual(unbound_jobs, 0)
        self.assertEqual(unbound_records, 0)
