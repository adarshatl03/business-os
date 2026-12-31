from rest_framework.exceptions import APIException


class UniqueConflict(APIException):
    status_code = 409
    default_code = "UNIQUE_CONFLICT"
    default_detail = "An organization with this slug already exists."
