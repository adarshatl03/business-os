from rest_framework.exceptions import APIException


class DraftRevisionConflict(APIException):
    status_code = 409
    default_code = "DRAFT_REVISION_CONFLICT"
    default_detail = "The application draft changed. Reload and try again."


class DependencyExists(APIException):
    status_code = 409
    default_code = "DEPENDENCY_EXISTS"
    default_detail = "Remove dependent configuration before detaching this entity."
