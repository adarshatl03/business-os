from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from records.access import require_record_action
from tenancy.access import get_visible_organization
from views.runtime import get_runtime_view
from views.serializers import RuntimeViewSerializer


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


class RuntimeViewDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RuntimeViewSerializer

    @extend_schema(responses={200: RuntimeViewSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        application_id: UUID,
        view_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        try:
            payload = get_runtime_view(
                organization=organization,
                membership=membership,
                application_id=application_id,
                view_id=view_id,
            )
        except DjangoValidationError as exc:
            if getattr(exc, "message_dict", {}).get("incompatible"):
                raise ValidationError(
                    {"view": "View is incompatible with the current schema."}
                ) from exc
            raise NotFound("View not found.") from exc
        except PermissionDenied:
            raise
        require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            entity_id=payload["entityId"],
        )
        return Response(RuntimeViewSerializer({**payload, "requestId": _request_id(request)}).data)
