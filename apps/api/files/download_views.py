from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from files.download import (
    authorize_download,
    download_expires_at,
    download_origin,
    file_metadata_payload,
    get_visible_file,
)
from files.serializers import FileDownloadResponseSerializer, FileMetadataResponseSerializer
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from records.access import require_record_action


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _raise_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "file" in message_dict:
        raise NotFound("File not found.") from exc
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


class FileMetadataView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: FileMetadataResponseSerializer})
    def get(self, request: Request, organization_id: UUID, file_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
        )
        try:
            stored = get_visible_file(
                organization=organization,
                actor=actor,
                membership=membership,
                decision=decision,
                file_id=file_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        payload = {**file_metadata_payload(stored), "requestId": getattr(request, "request_id", "")}
        return Response(FileMetadataResponseSerializer(payload).data)


class FileDownloadView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]

    @method_decorator(csrf_protect)
    @extend_schema(request=None, responses={200: FileDownloadResponseSerializer})
    def post(self, request: Request, organization_id: UUID, file_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
        )
        if request.data in ({}, None, ""):
            pass
        elif not isinstance(request.data, dict):
            raise ValidationError({"non_field_errors": ["Request body must be an empty object."]})
        else:
            unknown = sorted(request.data)
            if unknown:
                raise ValidationError({unknown[0]: "Unknown request keys are not allowed."})
        try:
            stored, download_url = authorize_download(
                organization=organization,
                actor=actor,
                membership=membership,
                decision=decision,
                file_id=file_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        payload = {
            "fileId": stored.id,
            "downloadUrl": download_url,
            "downloadOrigin": download_origin(),
            "expiresAt": download_expires_at(),
            "requestId": getattr(request, "request_id", ""),
        }
        return Response(FileDownloadResponseSerializer(payload).data)
