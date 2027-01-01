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

from files.attachments import (
    attachment_payload,
    link_record_attachment,
    list_record_attachments,
    unlink_record_attachment,
)
from files.serializers import (
    RecordAttachmentLinkResponseSerializer,
    RecordAttachmentLinkSerializer,
    RecordAttachmentListSerializer,
    RecordAttachmentUnlinkResponseSerializer,
    RecordAttachmentUnlinkSerializer,
)
from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from policy.field_masks import scrub_invisible_field_errors
from records.access import require_record_action
from records.concurrency import record_etag, resolve_expected_record_version
from tenancy.models import Membership


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _reject_unknown_keys(payload: object, allowed: set[str]) -> None:
    if not isinstance(payload, dict):
        raise ValidationError({"non_field_errors": ["Request body must be an object."]})
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValidationError({unknown[0]: "Unknown request keys are not allowed."})


def _raise_validation(
    exc: DjangoValidationError,
    membership: Membership | None = None,
) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if {"entity", "record", "file", "attachment"} & set(message_dict):
        raise NotFound("Record not found.") from exc
    if hasattr(exc, "message_dict"):
        payload = exc.message_dict
        if membership is not None:
            payload = scrub_invisible_field_errors(membership=membership, errors=payload)
        raise ValidationError(payload) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


class RecordAttachmentListView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: RecordAttachmentListSerializer})
    def get(self, request: Request, organization_id: UUID, record_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            record_id=record_id,
        )
        try:
            record, links = list_record_attachments(
                organization=organization,
                actor=actor,
                membership=membership,
                decision=decision,
                record_id=record_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        payload = {
            "recordId": record.id,
            "recordVersion": record.record_version,
            "items": [attachment_payload(link) for link in links],
            "requestId": _request_id(request),
        }
        response = Response(RecordAttachmentListSerializer(payload).data)
        response["ETag"] = record_etag(record.record_version)
        return response

    @method_decorator(csrf_protect)
    @extend_schema(
        request=RecordAttachmentLinkSerializer,
        responses={201: RecordAttachmentLinkResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, record_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.update",
            record_id=record_id,
            write=True,
        )
        _reject_unknown_keys(request.data, {"fieldId", "fileId", "expectedRecordVersion"})
        serializer = RecordAttachmentLinkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expected_record_version = resolve_expected_record_version(
            request=request,
            body_version=serializer.validated_data.get("expectedRecordVersion"),
        )
        try:
            link, record = link_record_attachment(
                organization=organization,
                actor=actor,
                membership=membership,
                decision=decision,
                record_id=record_id,
                field_id=serializer.validated_data["fieldId"],
                file_id=serializer.validated_data["fileId"],
                expected_record_version=expected_record_version,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        payload = {
            "attachment": attachment_payload(link),
            "recordVersion": record.record_version,
            "requestId": _request_id(request),
        }
        response = Response(RecordAttachmentLinkResponseSerializer(payload).data, status=201)
        response["ETag"] = record_etag(record.record_version)
        return response


class RecordAttachmentUnlinkView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]

    @method_decorator(csrf_protect)
    @extend_schema(
        request=RecordAttachmentUnlinkSerializer,
        responses={200: RecordAttachmentUnlinkResponseSerializer},
    )
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        record_id: UUID,
        attachment_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.update",
            record_id=record_id,
            write=True,
        )
        payload = request.data if isinstance(request.data, dict) else {}
        _reject_unknown_keys(payload, {"expectedRecordVersion"})
        serializer = RecordAttachmentUnlinkSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        expected_record_version = resolve_expected_record_version(
            request=request,
            body_version=serializer.validated_data.get("expectedRecordVersion"),
        )
        try:
            record = unlink_record_attachment(
                organization=organization,
                actor=actor,
                membership=membership,
                decision=decision,
                record_id=record_id,
                attachment_id=attachment_id,
                expected_record_version=expected_record_version,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        response = Response(
            RecordAttachmentUnlinkResponseSerializer(
                {
                    "recordId": record.id,
                    "recordVersion": record.record_version,
                    "requestId": _request_id(request),
                }
            ).data
        )
        response["ETag"] = record_etag(record.record_version)
        return response
