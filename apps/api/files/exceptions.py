from rest_framework.exceptions import APIException


class QuotaExceeded(APIException):
    status_code = 409
    default_code = "QUOTA_EXCEEDED"
    default_detail = "The upload quota was exceeded."
