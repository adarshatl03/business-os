from django.db import connection
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from health.serializers import HealthSerializer, ReadySerializer


class HealthView(APIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = HealthSerializer

    @extend_schema(responses={200: HealthSerializer})
    def get(self, request: Request) -> Response:
        payload = {
            "status": "ok",
            "service": "businessos-api",
            "requestId": getattr(request, "request_id", ""),
        }
        return Response(HealthSerializer(payload).data)


class ReadyView(APIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = ReadySerializer

    @extend_schema(
        responses={
            200: ReadySerializer,
            503: OpenApiResponse(response=ReadySerializer, description="Database unavailable"),
        }
    )
    def get(self, request: Request) -> Response:
        request_id = getattr(request, "request_id", "")
        try:
            connection.ensure_connection()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            payload = {
                "status": "unavailable",
                "service": "businessos-api",
                "database": "unavailable",
                "requestId": request_id,
            }
            return Response(ReadySerializer(payload).data, status=503)
        payload = {
            "status": "ready",
            "service": "businessos-api",
            "database": "ok",
            "requestId": request_id,
        }
        return Response(ReadySerializer(payload).data)
