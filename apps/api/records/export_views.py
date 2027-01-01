from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from records.access import require_record_action
from records.export_records import (
    create_export_artifact,
    download_export_artifact,
    export_csv_headers,
    get_export_artifact,
    require_record_export_read,
)
from records.models import ExportArtifact
from records.query_limits import QueryRateLimited
from records.serializers import ExportArtifactSerializer, RecordExportRequestSerializer


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _raise_export_validation(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "entity" in message_dict or "record" in message_dict or "export" in message_dict:
        messages = message_dict.get("export") or message_dict.get("record") or []
        if "entity" in message_dict or any("not found" in str(item).lower() for item in messages):
            raise NotFound("Record not found.") from exc
    if hasattr(exc, "message_dict"):
        raise ValidationError(exc.message_dict) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


def _rate_limited(exc: QueryRateLimited, request: Request) -> Response:
    response = Response(
        {
            "error": {
                "code": "RATE_LIMITED",
                "message": "Too many requests. Try again later.",
                "requestId": _request_id(request),
            }
        },
        status=429,
    )
    response["Retry-After"] = str(exc.retry_after)
    return response


def _artifact_response(payload: dict, request: Request, *, status: int = 200) -> Response:
    return Response(
        ExportArtifactSerializer({**payload, "requestId": _request_id(request)}).data,
        status=status,
    )


class EntityRecordExportView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RecordExportRequestSerializer

    @method_decorator(csrf_protect)
    @extend_schema(
        request=RecordExportRequestSerializer,
        responses={202: ExportArtifactSerializer},
    )
    def post(self, request: Request, organization_id: UUID, entity_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, export_decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.export",
            entity_id=entity_id,
        )
        read_decision = require_record_export_read(
            membership=membership,
            organization=organization,
            entity_id=entity_id,
        )
        payload = request.data if request.data not in (None, "") else {}
        serializer = RecordExportRequestSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        try:
            artifact = create_export_artifact(
                organization=organization,
                actor=actor,
                membership=membership,
                export_decision=export_decision,
                read_decision=read_decision,
                entity_id=entity_id,
                request=payload,
            )
        except QueryRateLimited as exc:
            return _rate_limited(exc, request)
        except DjangoValidationError as exc:
            _raise_export_validation(exc)
        return _artifact_response(artifact, request, status=202)


class ExportArtifactDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = ExportArtifactSerializer

    def get(self, request: Request, organization_id: UUID, export_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.export",
        )
        require_record_export_read(
            membership=membership,
            organization=organization,
            entity_id=_artifact_entity_id(organization, actor, export_id),
        )
        try:
            payload = get_export_artifact(
                organization=organization,
                actor=actor,
                artifact_id=export_id,
            )
        except DjangoValidationError as exc:
            _raise_export_validation(exc)
        return _artifact_response(payload, request)


class ExportArtifactDownloadView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: {"type": "string", "format": "binary"}})
    def get(self, request: Request, organization_id: UUID, export_id: UUID) -> HttpResponse:
        actor = _require_actor(request)
        organization, membership, export_decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.export",
        )
        entity_id = _artifact_entity_id(organization, actor, export_id)
        read_decision = require_record_export_read(
            membership=membership,
            organization=organization,
            entity_id=entity_id,
        )
        try:
            filename, content = download_export_artifact(
                organization=organization,
                actor=actor,
                membership=membership,
                export_decision=export_decision,
                read_decision=read_decision,
                artifact_id=export_id,
            )
        except QueryRateLimited as exc:
            return _rate_limited(exc, request)
        except DjangoValidationError as exc:
            _raise_export_validation(exc)
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        for header, value in export_csv_headers(filename).items():
            response[header] = value
        return response


def _artifact_entity_id(organization, actor: User, export_id: UUID) -> UUID:  # type: ignore[no-untyped-def]
    artifact = ExportArtifact.objects.filter(
        organization=organization,
        pk=export_id,
        actor=actor,
    ).first()
    if artifact is None:
        raise NotFound("Record not found.")
    return artifact.entity_id
