from __future__ import annotations

import json
import statistics
import time
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import seed_default_field_permissions
from policy.resolution import AuthorizationTarget
from records.models import EntityRecord
from records.query_indexes import sync_field_query_indexes
from records.query_lookups import search_record_lookups
from records.query_services import query_entity_records
from tenancy.models import Membership, Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

BENCHMARK_SLUG = "query-benchmark"
OWNER_EMAIL = "query-benchmark-owner@example.com"
EMPLOYEE_EMAIL = "query-benchmark-employee@example.com"
PEER_EMAIL = "query-benchmark-peer@example.com"
PASSWORD = "synthetic-pass-1"
RECORD_COUNT = 10_000
WARMUP = 20
SAMPLES = 100
MIX = (
    ("list", 60),
    ("title_eq", 15),
    ("amount_gte", 10),
    ("search", 10),
    ("sort_title", 5),
)


class Command(BaseCommand):
    help = "Seed synthetic query records and report local p50/p95/p99 for a documented mix."

    def handle(self, *args: object, **options: object) -> None:
        if connection.vendor != "postgresql":
            raise CommandError("benchmark_queries requires PostgreSQL.")
        settings.QUERY_RATE_LIMIT = 1_000_000
        fixture = self._ensure_fixture()
        mix = self._mix()
        results: dict[str, Any] = {
            "recordCount": RECORD_COUNT,
            "warmup": WARMUP,
            "samples": SAMPLES,
            "mix": {name: weight for name, weight in MIX},
            "queries": {},
        }
        for name in mix[:WARMUP]:
            self._run(name, fixture)
        timings: dict[str, list[float]] = {name: [] for name, _weight in MIX}
        overall: list[float] = []
        for name in mix:
            elapsed_ms = self._run(name, fixture)
            timings[name].append(elapsed_ms)
            overall.append(elapsed_ms)
        for name, values in timings.items():
            results["queries"][name] = _summary(values)
        results["overall"] = _summary(overall)
        lookup_times = []
        for _ in range(SAMPLES):
            started = time.perf_counter()
            search_record_lookups(
                organization=fixture["organization"],
                actor=fixture["employee"],
                membership=fixture["membership"],
                entity_id=fixture["entity"].id,
                search="Acme",
                page_size=20,
            )
            lookup_times.append((time.perf_counter() - started) * 1000)
        results["lookupSearch"] = _summary(lookup_times)
        self.stdout.write(json.dumps(results, indent=2, sort_keys=True))

    def _ensure_fixture(self) -> dict[str, Any]:
        owner = _activate(OWNER_EMAIL)
        employee = _activate(EMPLOYEE_EMAIL)
        peer = _activate(PEER_EMAIL)
        organization = provision_or_get(owner)
        with transaction.atomic():
            bind_tenant(organization)
            membership = _ensure_member(owner, employee, organization)
            _ensure_member(owner, peer, organization)
            workspace = Workspace.objects.get(organization=organization, is_default=True)
            application, _created = Application.objects.get_or_create(
                organization=organization,
                slug="requests",
                defaults={"workspace": workspace, "name": "Requests"},
            )
            entity, _created = Entity.objects.get_or_create(
                organization=organization,
                application=application,
                alias="request",
                defaults={"name": "Request"},
            )
            fields = _ensure_fields(organization, entity)
            schema = entity.active_version
            if schema is None:
                schema = EntityVersion.objects.create(
                    organization=organization,
                    entity=entity,
                    sequence=1,
                    schema={"alias": "request", "fields": []},
                    checksum="sha256:query-benchmark-1",
                    published_by=owner,
                    published_at=timezone.now(),
                )
                entity.active_version = schema
                entity.save(update_fields=["active_version", "updated_at"])
            existing = EntityRecord.objects.filter(organization=organization, entity=entity).count()
            if existing < RECORD_COUNT:
                _seed_records(
                    organization=organization,
                    entity=entity,
                    schema=schema,
                    fields=fields,
                    employee=employee,
                    peer=peer,
                    start=existing,
                )
            decision = authorize(
                membership=membership,
                action="record.read",
                target=AuthorizationTarget(
                    organization_id=organization.id,
                    entity_id=entity.id,
                ),
            )
        return {
            "organization": organization,
            "employee": employee,
            "membership": membership,
            "entity": entity,
            "fields": fields,
            "decision": decision,
        }

    def _mix(self) -> list[str]:
        names: list[str] = []
        for name, weight in MIX:
            names.extend([name] * weight)
        repeats = (SAMPLES + len(names) - 1) // len(names)
        return (names * repeats)[:SAMPLES]

    def _run(self, name: str, fixture: dict[str, Any]) -> float:
        fields = fixture["fields"]
        request: dict[str, Any]
        if name == "list":
            request = {"pageSize": 50}
        elif name == "title_eq":
            request = {
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": str(fields["title"].id)},
                    "right": {"type": "text", "value": "Title 7"},
                },
                "pageSize": 50,
            }
        elif name == "amount_gte":
            request = {
                "filter": {
                    "op": "gte",
                    "left": {"fieldId": str(fields["amount"].id)},
                    "right": {"type": "currency", "value": "9000.00"},
                },
                "pageSize": 50,
            }
        elif name == "search":
            request = {"search": "Title 1", "pageSize": 50}
        else:
            request = {
                "sort": [{"fieldId": str(fields["title"].id), "direction": "asc"}],
                "pageSize": 50,
            }
        started = time.perf_counter()
        with transaction.atomic():
            bind_tenant(fixture["organization"])
            query_entity_records(
                organization=fixture["organization"],
                actor=fixture["employee"],
                membership=fixture["membership"],
                decision=fixture["decision"],
                entity_id=fixture["entity"].id,
                request=request,
            )
        return (time.perf_counter() - started) * 1000


def _activate(email: str) -> User:
    user = User.objects.filter(email=email).first()
    if user is None:
        user = User.objects.create_user(email, PASSWORD)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def provision_or_get(owner: User):
    from tenancy.models import Organization

    organization = Organization.objects.filter(slug=BENCHMARK_SLUG).first()
    if organization is None:
        organization = provision_organization(
            actor=owner,
            name="Query Benchmark",
            slug=BENCHMARK_SLUG,
        )
    return organization


def _ensure_member(owner: User, user: User, organization) -> Membership:
    del owner
    from policy.seeding import sync_membership_role_assignment

    membership = Membership.objects.filter(
        organization=organization,
        user=user,
        status=Membership.Status.ACTIVE,
    ).first()
    if membership is None:
        membership = Membership.objects.create(
            organization=organization,
            user=user,
            role=Membership.Role.MEMBER,
            status=Membership.Status.ACTIVE,
        )
    sync_membership_role_assignment(membership=membership)
    return membership


def _ensure_fields(organization, entity) -> dict[str, EntityField]:
    specs = (
        ("title", "Title", "text", True, True, {"minLength": 0, "maxLength": 200, "trim": True}),
        (
            "amount",
            "Amount",
            "currency",
            True,
            False,
            {"currency": "INR", "precision": 18, "scale": 2},
        ),
        ("needed-on", "Needed on", "date", True, False, {}),
        (
            "notes",
            "Notes",
            "text",
            False,
            False,
            {"minLength": 0, "maxLength": 200, "trim": True},
        ),
        ("status", "Status", "text", False, True, {"minLength": 0, "maxLength": 40, "trim": True}),
    )
    fields: dict[str, EntityField] = {}
    for alias, label, field_type, indexed, searchable, configuration in specs:
        field = EntityField.objects.filter(entity=entity, alias=alias).first()
        if field is None:
            field = EntityField.objects.create(
                organization=organization,
                entity=entity,
                alias=alias,
                label=label,
                field_type=field_type,
                indexed=indexed,
                searchable=searchable,
                configuration=configuration,
            )
            seed_default_field_permissions(organization=organization, field=field)
        if field.indexed:
            sync_field_query_indexes(field)
        fields[alias.replace("-", "_")] = field
    return fields


def _seed_records(
    *,
    organization,
    entity,
    schema,
    fields: dict[str, EntityField],
    employee: User,
    peer: User,
    start: int,
) -> None:
    batch: list[EntityRecord] = []
    for index in range(start, RECORD_COUNT):
        owner = employee if index % 2 == 0 else peer
        batch.append(
            EntityRecord(
                id=uuid4(),
                organization=organization,
                entity=entity,
                schema_version=schema,
                data={
                    str(fields["title"].id): f"Title {index % 200}",
                    str(fields["amount"].id): f"{(index % 10000) / 10:.2f}",
                    str(fields["needed_on"].id): "2026-12-31",
                    str(fields["notes"].id): f"Note {index}",
                    str(fields["status"].id): "Open" if index % 3 else "Closed",
                },
                created_by=owner,
                updated_by=owner,
            )
        )
        if len(batch) == 500:
            EntityRecord.objects.bulk_create(batch)
            batch = []
    if batch:
        EntityRecord.objects.bulk_create(batch)


def _summary(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "p50Ms": round(_percentile(ordered, 50), 3),
        "p95Ms": round(_percentile(ordered, 95), 3),
        "p99Ms": round(_percentile(ordered, 99), 3),
        "meanMs": round(statistics.fmean(ordered), 3),
        "maxMs": round(ordered[-1], 3),
    }


def _percentile(ordered: list[float], percentile: int) -> float:
    if not ordered:
        return 0.0
    rank = max(0, min(len(ordered) - 1, int(round((percentile / 100) * (len(ordered) - 1)))))
    return ordered[rank]
