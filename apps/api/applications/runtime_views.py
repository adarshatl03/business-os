from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from applications.runtime import get_runtime_application, list_runtime_applications
from applications.serializers import RuntimeApplicationListSerializer, RuntimeApplicationSerializer
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from tenancy.access import get_visible_organization


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


class RuntimeApplicationCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RuntimeApplicationListSerializer

    @extend_schema(responses={200: RuntimeApplicationListSerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        return Response(
            RuntimeApplicationListSerializer(
                {
                    "applications": list_runtime_applications(organization=organization),
                    "requestId": _request_id(request),
                }
            ).data
        )


class RuntimeApplicationDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RuntimeApplicationSerializer

    @extend_schema(responses={200: RuntimeApplicationSerializer})
    def get(self, request: Request, organization_id: UUID, application_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        try:
            payload = get_runtime_application(
                organization=organization,
                application_id=application_id,
            )
        except DjangoValidationError as exc:
            raise NotFound("Application not found.") from exc
        return Response(
            RuntimeApplicationSerializer({**payload, "requestId": _request_id(request)}).data
        )
