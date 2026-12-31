from rest_framework.exceptions import APIException


class RecordVersionConflict(APIException):
    status_code = 409
    default_code = "RECORD_VERSION_CONFLICT"
    default_detail = "The record changed. Reload and try again."


class SchemaVersionConflict(APIException):
    status_code = 409
    default_code = "SCHEMA_VERSION_CONFLICT"
    default_detail = "The entity schema version changed. Reload and try again."


class RecordDependencyExists(APIException):
    status_code = 409
    default_code = "DEPENDENCY_EXISTS"
    default_detail = "Remove lookup references before deleting this record."


class RecordUniqueConflict(APIException):
    status_code = 409
    default_code = "UNIQUE_CONFLICT"
    default_detail = "A record with this unique value already exists."


class IdempotencyKeyReused(APIException):
    status_code = 409
    default_code = "IDEMPOTENCY_KEY_REUSED"
    default_detail = "This idempotency key was already used with a different payload."
