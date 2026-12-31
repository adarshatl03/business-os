from django.contrib import admin

from records.models import (
    EntityRecord,
    IdempotencyReceipt,
    RecordLink,
    RecordRevision,
    RecordSequence,
    RecordUniqueValue,
)
from tenancy.admin import DeniedTenantAdmin


@admin.register(EntityRecord)
class EntityRecordAdmin(DeniedTenantAdmin):
    list_display = (
        "organization",
        "entity",
        "schema_version",
        "record_version",
        "deleted_at",
        "created_at",
    )
    list_filter = ("deleted_at",)
    search_fields = ("id", "organization__slug")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(RecordLink)
class RecordLinkAdmin(DeniedTenantAdmin):
    list_display = (
        "organization",
        "source_record",
        "source_field",
        "target_record",
        "created_at",
    )
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(RecordUniqueValue)
class RecordUniqueValueAdmin(DeniedTenantAdmin):
    list_display = (
        "organization",
        "entity",
        "field",
        "record",
        "created_at",
    )
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(RecordSequence)
class RecordSequenceAdmin(DeniedTenantAdmin):
    list_display = (
        "organization",
        "entity",
        "field",
        "next_value",
        "updated_at",
    )
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(IdempotencyReceipt)
class IdempotencyReceiptAdmin(DeniedTenantAdmin):
    list_display = (
        "organization",
        "actor",
        "operation",
        "resource_id",
        "expires_at",
    )
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(RecordRevision)
class RecordRevisionAdmin(DeniedTenantAdmin):
    list_display = (
        "organization",
        "record",
        "record_version",
        "event",
        "created_at",
    )
    readonly_fields = ("id", "created_at")
