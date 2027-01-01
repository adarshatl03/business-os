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

from files.models import StoredFile
from files.serializers import (
    FileUploadFinalizeResponseSerializer,
    FileUploadInitiateResponseSerializer,
    FileUploadInitiateSerializer,
)
from files.services import finalize_upload, initiate_upload, upload_expires_at
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from records.access import require_record_action


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _raise_validation(exc: DjangoValidationError) -> None:
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


class FileUploadInitiateView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]

    @method_decorator(csrf_protect)
    @extend_schema(
        request=FileUploadInitiateSerializer,
        responses={201: FileUploadInitiateResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.create",
            write=True,
        )
        if not isinstance(request.data, dict):
            raise ValidationError({"non_field_errors": ["Request body must be an object."]})
        unknown = sorted(
            set(request.data) - {"filename", "contentType", "sizeBytes", "classification"}
        )
        if unknown:
            raise ValidationError({unknown[0]: "Unknown request keys are not allowed."})
        serializer = FileUploadInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            stored, upload_url, headers = initiate_upload(
                organization=organization,
                actor=actor,
                filename=serializer.validated_data["filename"],
                content_type=serializer.validated_data["contentType"],
                size_bytes=serializer.validated_data["sizeBytes"],
                classification=serializer.validated_data["classification"],
            )
        except DjangoValidationError as exc:
            _raise_validation(exc)
        payload = {
            "fileId": stored.id,
            "status": stored.status,
            "uploadUrl": upload_url,
            "uploadHeaders": headers,
            "expiresAt": upload_expires_at(),
            "requestId": getattr(request, "request_id", ""),
        }
        return Response(FileUploadInitiateResponseSerializer(payload).data, status=201)


class FileUploadFinalizeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]

    @method_decorator(csrf_protect)
    @extend_schema(
        request=None,
        responses={200: FileUploadFinalizeResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, file_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.create",
            write=True,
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
            stored = finalize_upload(
                organization=organization,
                actor=actor,
                file_id=file_id,
            )
        except StoredFile.DoesNotExist as exc:
            raise NotFound("File not found.") from exc
        except DjangoValidationError as exc:
            _raise_validation(exc)
        payload = {
            "fileId": stored.id,
            "status": stored.status,
            "scanStatus": stored.scan_status,
            "sizeBytes": stored.size_bytes,
            "checksum": stored.checksum,
            "requestId": getattr(request, "request_id", ""),
        }
        return Response(FileUploadFinalizeResponseSerializer(payload).data)
