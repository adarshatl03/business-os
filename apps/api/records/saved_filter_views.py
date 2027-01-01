from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotAuthenticated, NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.models import User
from records.access import require_record_action
from records.models import SavedFilter
from records.saved_filters import (
    create_saved_filter,
    delete_saved_filter,
    list_saved_filters,
    load_saved_filter,
)
from records.serializers import (
    SavedFilterCreateSerializer,
    SavedFilterListSerializer,
    SavedFilterResponseSerializer,
)
from tenancy.access import get_visible_organization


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


def _saved_filter_payload(saved: SavedFilter) -> dict:
    return {
        "id": saved.id,
        "entityId": saved.entity_id,
        "name": saved.name,
        "formatVersion": saved.format_version,
        "schemaVersionId": saved.schema_version_id,
        "query": saved.query,
        "createdAt": saved.created_at,
        "updatedAt": saved.updated_at,
    }


def _raise_saved_filter_error(exc: DjangoValidationError) -> None:
    message_dict = getattr(exc, "message_dict", {})
    parts: list[str] = []
    for values in message_dict.values():
        items = values if isinstance(values, list) else [values]
        parts.extend(str(item) for item in items)
    messages = " ".join(parts)
    if "not found" in messages.lower():
        raise NotFound("Saved filter not found.") from exc
    if "record read access" in messages.lower() or "active membership" in messages.lower():
        raise PermissionDenied("You cannot manage this organization.") from exc
    raise ValidationError(message_dict or {"non_field_errors": exc.messages}) from exc


class EntitySavedFilterCollectionView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SavedFilterCreateSerializer

    @extend_schema(responses={200: SavedFilterListSerializer})
    def get(self, request: Request, organization_id: UUID, entity_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            entity_id=entity_id,
        )
        try:
            items = list_saved_filters(
                organization=organization,
                actor=actor,
                entity_id=entity_id,
            )
        except DjangoValidationError as exc:
            _raise_saved_filter_error(exc)
        return Response(
            SavedFilterListSerializer(
                {
                    "items": [_saved_filter_payload(item) for item in items],
                    "requestId": _request_id(request),
                }
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(
        request=SavedFilterCreateSerializer,
        responses={201: SavedFilterResponseSerializer},
    )
    def post(self, request: Request, organization_id: UUID, entity_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership, _decision = require_record_action(
            actor=actor,
            organization_id=organization_id,
            action="record.read",
            entity_id=entity_id,
            write=True,
        )
        payload = request.data if isinstance(request.data, dict) else {}
        _reject_unknown_keys(payload, {"name", "query"})
        serializer = SavedFilterCreateSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        try:
            saved = create_saved_filter(
                organization=organization,
                actor=actor,
                entity_id=entity_id,
                name=serializer.validated_data["name"],
                query=serializer.validated_data["query"],
            )
        except IntegrityError as exc:
            raise ValidationError(
                {"name": "A saved filter with this name already exists."}
            ) from exc
        except DjangoValidationError as exc:
            _raise_saved_filter_error(exc)
        return Response(
            SavedFilterResponseSerializer(
                {"savedFilter": _saved_filter_payload(saved), "requestId": _request_id(request)}
            ).data,
            status=201,
        )


class SavedFilterDetailView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SavedFilterResponseSerializer

    @extend_schema(responses={200: SavedFilterResponseSerializer})
    def get(self, request: Request, organization_id: UUID, filter_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        try:
            saved = load_saved_filter(
                organization=organization,
                actor=actor,
                filter_id=filter_id,
            )
        except DjangoValidationError as exc:
            _raise_saved_filter_error(exc)
        return Response(
            SavedFilterResponseSerializer(
                {"savedFilter": _saved_filter_payload(saved), "requestId": _request_id(request)}
            ).data
        )

    @method_decorator(csrf_protect)
    @extend_schema(responses={200: SavedFilterResponseSerializer})
    def delete(self, request: Request, organization_id: UUID, filter_id: UUID) -> Response:
        actor = _require_actor(request)
        organization, _membership = get_visible_organization(
            actor=actor,
            organization_id=organization_id,
        )
        saved = SavedFilter.objects.filter(
            organization=organization,
            owner=actor,
            pk=filter_id,
        ).first()
        if saved is None:
            raise NotFound("Saved filter not found.")
        payload = _saved_filter_payload(saved)
        try:
            delete_saved_filter(
                organization=organization,
                actor=actor,
                filter_id=filter_id,
            )
        except DjangoValidationError as exc:
            _raise_saved_filter_error(exc)
        return Response(
            SavedFilterResponseSerializer(
                {"savedFilter": payload, "requestId": _request_id(request)}
            ).data
        )
