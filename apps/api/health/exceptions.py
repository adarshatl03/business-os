from rest_framework.response import Response
from rest_framework.views import exception_handler


def safe_exception_handler(exc, context):
    response = exception_handler(exc, context)
    request = context.get("request")
    request_id = ""
    if request is not None:
        request_id = request.headers.get("X-Request-Id", "")
    if response is None:
        return Response(
            {
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred.",
                    "requestId": request_id,
                }
            },
            status=500,
        )
    return response
