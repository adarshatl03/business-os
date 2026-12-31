from rest_framework.exceptions import APIException


class DraftRevisionConflict(APIException):
    status_code = 409
    default_code = "DRAFT_REVISION_CONFLICT"
    default_detail = "The application draft changed. Reload and try again."


class DependencyExists(APIException):
    status_code = 409
    default_code = "DEPENDENCY_EXISTS"
    default_detail = "Remove dependent configuration before detaching this entity."


class DraftInvalid(APIException):
    status_code = 400
    default_code = "DRAFT_INVALID"
    default_detail = "The application draft is not valid."

    def __init__(self, issues: list[dict[str, str]]) -> None:
        super().__init__(detail={"detail": self.default_detail, "issues": issues})


class MigrationRequired(APIException):
    status_code = 409
    default_code = "MIGRATION_REQUIRED"
    default_detail = "Incompatible schema changes need an approved migration before publish."
