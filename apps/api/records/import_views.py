from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from records.access import require_record_action
from records.import_preview import (
    create_import_preview,
    get_import_preview,
    update_import_preview_mapping,
)
from records.serializers import ImportPreviewMappingUpdateSerializer, ImportPreviewSerializer


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _raise_import_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "entity" in message_dict or "schemaVersionId" in message_dict:
        raise NotFound("Record not found.") from exc
    import_messages = message_dict.get("import") if isinstance(message_dict, dict) else None
    if import_messages and any("not found" in str(item).lower() for item in import_messages):
        raise NotFound("Import preview not found.") from exc
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


def _reject_unknown_keys(payload: object, allowed: set[str]) -> None:
    if not isinstance(payload, dict):
        raise ValidationError({"non_field_errors": ["Request body must be an object."]})
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValidationError({unknown[0]: "Unknown request keys are not allowed."})


def _preview_response(payload: dict, request: Request, *, status: int = 200) -> Response:
    return Response(
        ImportPreviewSerializer({**payload, "requestId": _request_id(request)}).data,
        status=status,
    )


class EntityImportCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    serializer_class = ImportPreviewSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request={
            "multipart/form-data": {
                "type": "object",
                "properties": {
                    "file": {"type": "string", "format": "binary"},
                    "mapping": {"type": "string"},
                },
                "required": ["file"],
            }
        },
        responses={201: ImportPreviewSerializer},
    )
    def post(self, request: Request, organization_id: UUID, entity_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.create",
            entity_id=entity_id,
            write=True,
        )
        extra_keys = set(request.data.keys()) | set(request.FILES.keys())
        _reject_unknown_keys({key: True for key in extra_keys}, {"file", "mapping"})
        try:
            payload = create_import_preview(
                organization=organization,
                actor=actor,
                membership=membership,
                entity_id=entity_id,
                upload=request.FILES.get("file"),
                mapping_payload=request.data.get("mapping"),
            )
        except DjangoValidationError as exc:
            _raise_import_validation(exc)
        return _preview_response(payload, request, status=201)


class ImportPreviewDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ImportPreviewSerializer

    def _authorized(
        self,
        request: Request,
        organization_id: UUID,
        *,
        write: bool,
    ):
        actor = _require_actor(request)
        organization, membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.create",
            write=write,
        )
        return actor, organization, membership

    @extend_schema(responses={200: ImportPreviewSerializer})
    def get(self, request: Request, organization_id: UUID, import_id: UUID) -> Response:
        actor, organization, membership = self._authorized(request, organization_id, write=False)
        try:
            payload = get_import_preview(
                organization=organization,
                actor=actor,
                membership=membership,
                preview_id=import_id,
            )
        except DjangoValidationError as exc:
            _raise_import_validation(exc)
        return _preview_response(payload, request)

    @method_decorator(csrf_protect)
    @extend_schema(
        request=ImportPreviewMappingUpdateSerializer,
        responses={200: ImportPreviewSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, import_id: UUID) -> Response:
        actor, organization, membership = self._authorized(request, organization_id, write=True)
        _reject_unknown_keys(request.data, {"mapping"})
        serializer = ImportPreviewMappingUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = update_import_preview_mapping(
                organization=organization,
                actor=actor,
                membership=membership,
                preview_id=import_id,
                mapping_payload=serializer.validated_data["mapping"],
            )
        except DjangoValidationError as exc:
            _raise_import_validation(exc)
        return _preview_response(payload, request)
