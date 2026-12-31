from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from policy.field_masks import mask_record_data, scrub_invisible_field_errors
from records.access import require_record_action
from records.concurrency import record_etag, resolve_expected_record_version
from records.idempotency import hash_record_create, require_idempotency_key
from records.links import assemble_lookup_displays
from records.models import EntityRecord
from records.serializers import (
    RecordCreateSerializer,
    RecordDeletedListSerializer,
    RecordDeleteSerializer,
    RecordHistorySerializer,
    RecordListSerializer,
    RecordResponseSerializer,
    RecordRestoreSerializer,
    RecordUpdateSerializer,
)
from records.services import (
    create_entity_record,
    delete_entity_record,
    get_entity_record,
    get_record_history,
    list_deleted_entity_records,
    list_entity_records,
    restore_entity_record,
    update_entity_record,
)
from tenancy.models import Membership

IDEMPOTENCY_HEADER = OpenApiParameter(
    name="Idempotency-Key",
    type=str,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Client-generated key matching ^[A-Za-z0-9._-]{8,128}$.",
)


def _require_actor(request: Request) -> User:
    actor = request.user
    if not isinstance(actor, User) or not actor.is_authenticated:
        raise NotAuthenticated("Authentication required.")
    return actor


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _record_response(
    record: EntityRecord,
    membership: Membership,
    actor: User,
    request: Request,
) -> Response:
    response = Response(
        RecordResponseSerializer(
            {
                "record": _record_payload(record, membership, actor),
                "requestId": _request_id(request),
            }
        ).data
    )
    response["ETag"] = record_etag(record.record_version)
    return response


def _record_payload(
    record: EntityRecord,
    membership: Membership,
    actor: User,
    *,
    include_deleted: bool = False,
) -> dict:
    data = mask_record_data(membership=membership, data=record.data)
    payload = {
        "id": record.id,
        "organizationId": record.organization_id,
        "entityId": record.entity_id,
        "schemaVersionId": record.schema_version_id,
        "recordVersion": record.record_version,
        "data": data,
        "lookups": assemble_lookup_displays(
            organization=record.organization,
            record=record,
            membership=membership,
            actor=actor,
            data=data,
        ),
        "createdById": record.created_by_id,
        "updatedById": record.updated_by_id,
        "createdAt": record.created_at,
        "updatedAt": record.updated_at,
    }
    if include_deleted:
        payload["deletedAt"] = record.deleted_at
    return payload


def _raise_validation(
    exc: DjangoValidationError,
    membership: Membership | None = None,
) -> None:
    message_dict = getattr(exc, "message_dict", {})
    if "entity" in message_dict or "record" in message_dict or "schemaVersionId" in message_dict:
        raise NotFound("Record not found.") from exc
    if hasattr(exc, "message_dict"):
        payload = exc.message_dict
        if membership is not None:
            payload = scrub_invisible_field_errors(membership=membership, errors=payload)
        raise ValidationError(payload) from exc
    raise ValidationError({"non_field_errors": exc.messages}) from exc


def _reject_unknown_keys(payload: object, allowed: set[str]) -> None:
    if not isinstance(payload, dict):
        raise ValidationError({"non_field_errors": ["Request body must be an object."]})
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValidationError({unknown[0]: "Unknown request keys are not allowed."})


class EntityRecordCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RecordCreateSerializer

    @extend_schema(responses={200: RecordListSerializer})
    def get(self, request: Request, organization_id: UUID, entity_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            entity_id=entity_id,
        )
        try:
            entity, records = list_entity_records(
                organization=organization,
                actor=actor,
                decision=decision,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        return Response(
            RecordListSerializer(
                {
                    "entityId": entity.id,
                    "items": [_record_payload(record, membership, actor) for record in records],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=RecordCreateSerializer,
        responses={201: RecordResponseSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    def post(self, request: Request, organization_id: UUID, entity_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.create",
            entity_id=entity_id,
            write=True,
        )
        _reject_unknown_keys(request.data, {"schemaVersionId", "data"})
        serializer = RecordCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        idempotency_key = require_idempotency_key(request)
        request_hash = hash_record_create(
            entity_id=entity_id,
            schema_version_id=serializer.validated_data["schemaVersionId"],
            data=serializer.validated_data["data"],
        )
        try:
            record = create_entity_record(
                organization=organization,
                actor=actor,
                membership=membership,
                entity_id=entity_id,
                schema_version_id=serializer.validated_data["schemaVersionId"],
                data=serializer.validated_data["data"],
                decision=decision,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        response = _record_response(record, membership, actor, request)
        response.status_code = 201
        return response


class EntityDeletedRecordCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RecordDeletedListSerializer

    @extend_schema(responses={200: RecordDeletedListSerializer})
    def get(self, request: Request, organization_id: UUID, entity_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            entity_id=entity_id,
        )
        try:
            entity, records = list_deleted_entity_records(
                organization=organization,
                actor=actor,
                decision=decision,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        return Response(
            RecordDeletedListSerializer(
                {
                    "entityId": entity.id,
                    "items": [
                        _record_payload(record, membership, actor, include_deleted=True)
                        for record in records
                    ],
                    "requestId": _request_id(request),
                }
            ).data
        )


class EntityRecordHistoryView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RecordHistorySerializer

    @extend_schema(responses={200: RecordHistorySerializer})
    def get(self, request: Request, organization_id: UUID, record_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            record_id=record_id,
        )
        try:
            record, items = get_record_history(
                organization=organization,
                actor=actor,
                membership=membership,
                decision=decision,
                record_id=record_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        return Response(
            RecordHistorySerializer(
                {
                    "recordId": record.id,
                    "items": items,
                    "requestId": _request_id(request),
                }
            ).data
        )


class EntityRecordRestoreView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RecordRestoreSerializer

    @method_decorator(csrf_protect)
    @extend_schema(request=RecordRestoreSerializer, responses={200: RecordResponseSerializer})
    def post(
        self,
        request: Request,
        organization_id: UUID,
        record_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.delete",
            record_id=record_id,
            write=True,
        )
        payload = request.data if isinstance(request.data, dict) else {}
        _reject_unknown_keys(payload, {"expectedRecordVersion"})
        serializer = RecordRestoreSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        expected_record_version = resolve_expected_record_version(
            request=request,
            body_version=serializer.validated_data.get("expectedRecordVersion"),
        )
        try:
            record = restore_entity_record(
                organization=organization,
                actor=actor,
                decision=decision,
                record_id=record_id,
                expected_record_version=expected_record_version,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        return _record_response(record, membership, actor, request)


class EntityRecordDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = RecordUpdateSerializer

    @extend_schema(responses={200: RecordResponseSerializer})
    def get(self, request: Request, organization_id: UUID, record_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            record_id=record_id,
        )
        try:
            record = get_entity_record(
                organization=organization,
                actor=actor,
                decision=decision,
                record_id=record_id,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        return _record_response(record, membership, actor, request)

    @method_decorator(csrf_protect)
    @extend_schema(request=RecordUpdateSerializer, responses={200: RecordResponseSerializer})
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        record_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.update",
            record_id=record_id,
            write=True,
        )
        _reject_unknown_keys(
            request.data,
            {"schemaVersionId", "expectedRecordVersion", "changes", "unsetFieldIds"},
        )
        serializer = RecordUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expected_record_version = resolve_expected_record_version(
            request=request,
            body_version=serializer.validated_data.get("expectedRecordVersion"),
        )
        try:
            record = update_entity_record(
                organization=organization,
                actor=actor,
                membership=membership,
                decision=decision,
                record_id=record_id,
                schema_version_id=serializer.validated_data["schemaVersionId"],
                expected_record_version=expected_record_version,
                changes=serializer.validated_data["changes"],
                unset_field_ids=serializer.validated_data.get("unsetFieldIds"),
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        return _record_response(record, membership, actor, request)

    @method_decorator(csrf_protect)
    @extend_schema(request=RecordDeleteSerializer, responses={200: RecordResponseSerializer})
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        record_id: UUID,
    ) -> Response:
        actor = _require_actor(request)
        organization, membership, decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.delete",
            record_id=record_id,
            write=True,
        )
        payload = request.data if isinstance(request.data, dict) else {}
        _reject_unknown_keys(payload, {"expectedRecordVersion"})
        serializer = RecordDeleteSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        expected_record_version = resolve_expected_record_version(
            request=request,
            body_version=serializer.validated_data.get("expectedRecordVersion"),
        )
        try:
            record = delete_entity_record(
                organization=organization,
                actor=actor,
                decision=decision,
                record_id=record_id,
                expected_record_version=expected_record_version,
            )
        except DjangoValidationError as exc:
            _raise_validation(exc, membership)
        return _record_response(record, membership, actor, request)
