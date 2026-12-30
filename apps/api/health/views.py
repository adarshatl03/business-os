from django.db import connection
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    def get(self, request: Request) -> Response:
        return Response(
            {
                "status": "ok",
                "service": "businessos-api",
                "requestId": request.headers.get("X-Request-Id", ""),
            }
        )


class ReadyView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    def get(self, request: Request) -> Response:
        request_id = request.headers.get("X-Request-Id", "")
        try:
            connection.ensure_connection()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            return Response(
                {
                    "status": "unavailable",
                    "service": "businessos-api",
                    "database": "unavailable",
                    "requestId": request_id,
                },
                status=503,
            )
        return Response(
            {
                "status": "ready",
                "service": "businessos-api",
                "database": "ok",
                "requestId": request_id,
            }
        )
